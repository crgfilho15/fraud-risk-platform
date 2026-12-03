"""Explain one prediction: which features pushed the risk up, and by how much.

SHAP gives each feature a contribution in log-odds (the model's raw margin), and
    base value + sum of contributions = raw margin of the model
so the explanation always adds up to the score. We explain the inner gradient boosting on the
already-transformed matrix. For this model the preprocessing is one column per feature
(numbers pass through, categories become integer codes), so column i is feature i.

Note: the contributions explain the RAW model margin, not the calibrated probability. The
calibrator is a monotonic map on top, so the order of the reasons is still valid.
"""

import numpy as np
import pandas as pd
import shap
from sklearn.pipeline import Pipeline

from fraudrisk.models.dataset import FEATURES


def build_explainer(pipeline: Pipeline) -> shap.TreeExplainer:
    """TreeExplainer on the fitted gradient boosting step (exact, no sampling)."""
    return shap.TreeExplainer(pipeline.named_steps["model"])


def shap_values(
    pipeline: Pipeline, explainer: shap.TreeExplainer, X: pd.DataFrame
) -> tuple[np.ndarray, float]:
    """Return (contributions with shape rows x features, base value), both in log-odds."""
    matrix = pipeline.named_steps["pre"].transform(X[FEATURES])
    values = np.asarray(explainer.shap_values(matrix))
    if values.ndim == 3:  # some versions return one slice per class
        values = values[..., 1]
    if values.shape[1] != len(FEATURES):
        raise ValueError("preprocessing must keep one column per feature for SHAP names to hold")
    base = np.ravel(explainer.expected_value)[-1]
    return values, float(base)


def top_reasons(
    values: np.ndarray, X: pd.DataFrame, k: int = 3, feature_names: list[str] = FEATURES
) -> list[list[dict]]:
    """For each row, the k features that raised the risk the most (positive contributions only).

    Each reason carries the feature name, the value the transaction had, and the contribution.
    A row can have fewer than k reasons if few features push the risk up.
    """
    result = []
    for row_values, (_, row) in zip(values, X[feature_names].iterrows(), strict=True):
        order = np.argsort(-row_values)[:k]
        result.append(
            [
                {
                    "feature": feature_names[i],
                    "value": row[feature_names[i]],
                    "contribution": float(row_values[i]),
                }
                for i in order
                if row_values[i] > 0
            ]
        )
    return result


def global_importance(values: np.ndarray, feature_names: list[str] = FEATURES) -> pd.Series:
    """Mean absolute contribution per feature, largest first: what the model relies on overall."""
    return pd.Series(np.abs(values).mean(axis=0), index=feature_names).sort_values(ascending=False)
