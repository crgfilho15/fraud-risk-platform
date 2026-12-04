"""Scoring logic, separate from HTTP: turn features into probability + reasons.

Keeping this apart from FastAPI means it can be tested without a web server, and the web
layer stays thin (validate, call, return).
"""

import math
from dataclasses import dataclass
from pathlib import Path

import mlflow
import pandas as pd
import shap
import skops.io
from mlflow import MlflowClient

from fraudrisk.config import mlflow_tracking_uri, model_name
from fraudrisk.models.calibration import CalibratedScorer
from fraudrisk.models.dataset import CATEGORICAL_FEATURES, FEATURES, NUMERIC_FEATURES
from fraudrisk.models.explain import build_explainer, shap_values, top_reasons
from fraudrisk.models.tracking import TRUSTED_TYPES

TOP_K = 3


@dataclass
class ScoringService:
    """Everything needed to answer one /score call. Built once at startup, reused per request."""

    scorer: CalibratedScorer
    explainer: shap.TreeExplainer
    threshold: float
    model_name: str
    model_version: str

    @classmethod
    def from_scorer(
        cls, scorer: CalibratedScorer, threshold: float, name: str, version: str
    ) -> "ScoringService":
        return cls(scorer, build_explainer(scorer.model), threshold, name, version)

    def score(self, features: dict) -> dict:
        row = pd.DataFrame([features])[FEATURES]
        # None (first transaction of a card) becomes NaN, which the model handles natively.
        row[NUMERIC_FEATURES] = row[NUMERIC_FEATURES].astype("float64")
        probability = float(self.scorer.predict_proba(row)[0, 1])
        values, _ = shap_values(self.scorer.model, self.explainer, row)
        reasons = [_json_safe(r) for r in top_reasons(values, row, k=TOP_K)[0]]
        return {
            "probability": probability,
            "flagged": probability >= self.threshold,
            "threshold": self.threshold,
            "reasons": reasons,
            "model_version": self.model_version,
        }


def _json_safe(reason: dict) -> dict:
    """numpy numbers and NaN are not valid JSON values; turn them into plain Python."""
    value = reason["value"]
    if reason["feature"] in CATEGORICAL_FEATURES:
        value = str(value)
    else:
        value = None if value is None or math.isnan(value) else float(value)
    return {"feature": reason["feature"], "value": value, "contribution": reason["contribution"]}


def _load_skops_model(model_uri: str) -> CalibratedScorer:
    """Download the model files and load them with OUR list of trusted types.

    `mlflow.sklearn.load_model` reads the trusted types from the model file itself, so a forged
    file could trust anything; MLflow then blocks loading unless an env flag allows code
    execution. Here the allow-list is the constant TRUSTED_TYPES in our code: skops refuses
    every type that is not in it.
    """
    folder = Path(mlflow.artifacts.download_artifacts(model_uri))
    return skops.io.load(folder / "model.skops", trusted=TRUSTED_TYPES)


def load_registered_model() -> ScoringService:
    """Load the LATEST registered version of the model, and the threshold of its training run.

    Fails at startup if the registry has no model: better to refuse to start than to answer
    every request with an error.
    """
    mlflow.set_tracking_uri(mlflow_tracking_uri())
    client = MlflowClient()
    name = model_name()
    # Newest first, one result: the search is paginated, so max() over a page could miss it.
    versions = client.search_model_versions(
        f"name='{name}'", order_by=["version_number DESC"], max_results=1
    )
    if not versions:
        raise RuntimeError(
            f"No registered model '{name}' in {mlflow_tracking_uri()}. "
            "Run `python -m fraudrisk.models.experiment` first."
        )
    latest = versions[0]
    scorer = _load_skops_model(f"models:/{name}/{latest.version}")
    threshold = client.get_run(latest.run_id).data.metrics["calibrated_threshold"]
    return ScoringService.from_scorer(scorer, threshold, name, str(latest.version))
