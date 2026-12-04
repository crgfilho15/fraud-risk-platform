"""Log one experiment to MLflow: params, metrics, data window, git commit, model registry.

MLflow is the lab notebook of the project: every run keeps what was trained, on which dates,
with which code and which numbers, so a result can be traced and a model can be reloaded.
"""

import json
import subprocess
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no window: we only save files
import matplotlib.pyplot as plt  # noqa: E402
import mlflow  # noqa: E402
import pandas as pd  # noqa: E402

from fraudrisk.config import mlflow_tracking_uri  # noqa: E402
from fraudrisk.models.dataset import (  # noqa: E402
    LABEL,
    TEST_START,
    VALID_START,
)
from fraudrisk.models.estimators import SEED  # noqa: E402
from fraudrisk.models.train import COST_FN, COST_FP  # noqa: E402

EXPERIMENT = "fraud-risk"
REGISTERED_MODEL = "fraud-gradient-boosting"
# MLflow saves sklearn models with skops, which refuses types it does not know (loading a
# pickle can run code). These are the types in OUR file: our two classes and scikit-learn
# internals. TreePredictor is listed on purpose: a forged file could crash on it, so only load
# model files this project made itself.
TRUSTED_TYPES = [
    "fraudrisk.models.calibration.CalibratedScorer",
    "fraudrisk.models.calibration.Calibrator",
    "functools.partial",
    "sklearn.ensemble._hist_gradient_boosting.predictor.TreePredictor",
    "sklearn.utils.validation.check_array",
]
MODEL_PARAMS = ("class_weight", "learning_rate", "max_iter", "max_leaf_nodes", "early_stopping")


def git_info() -> dict[str, str]:
    """Current commit and whether the working tree has uncommitted changes.

    Without git (or outside a repository) the commit is "unknown" and the tree counts as clean.
    """

    def git(*args: str) -> str:
        try:
            out = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
        except FileNotFoundError:  # no git binary, e.g. in the slim Docker image
            return ""
        return out.stdout.strip() if out.returncode == 0 else ""

    return {
        "git_commit": git("rev-parse", "HEAD") or "unknown",
        "git_dirty": str(bool(git("status", "--porcelain"))),
    }


def data_window(splits: dict[str, pd.DataFrame]) -> dict[str, str]:
    """Rows, dates and fraud rate of each split, as flat params."""
    window = {}
    for name, part in splits.items():
        window[f"data_{name}_start"] = str(part["timestamp"].min())
        window[f"data_{name}_end"] = str(part["timestamp"].max())
        window[f"data_{name}_rows"] = str(len(part))
        window[f"data_{name}_fraud_rate"] = f"{part[LABEL].mean():.4f}"
    return window


def reliability_plot(before: list[dict], after: list[dict], path: Path) -> None:
    """Predicted vs observed fraud share per band, before and after calibration."""
    fig, ax = plt.subplots(figsize=(5, 5))
    ax.plot([0, 1], [0, 1], "k--", label="perfect")
    for rows, label in ((before, "raw score"), (after, "calibrated")):
        ax.plot(
            [r["mean_predicted"] for r in rows],
            [r["observed"] for r in rows],
            marker="o",
            label=label,
        )
    ax.set_xlabel("mean predicted")
    ax.set_ylabel("observed fraud share")
    ax.set_title("Reliability on test")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def log_experiment(exp: dict) -> str:
    """Write one MLflow run and register the chosen model. Returns the run id."""
    mlflow.set_tracking_uri(mlflow_tracking_uri())
    mlflow.set_experiment(EXPERIMENT)
    result, cal, name = exp["result"], exp["calibration"], exp["model_name"]
    final_step = result["models"][name].named_steps["model"]
    git = git_info()

    with mlflow.start_run() as run, tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        mlflow.set_tags({**git, "chosen_model": name, "data": "synthetic"})
        mlflow.log_params(
            {
                "seed": SEED,
                "cost_fn": COST_FN,
                "cost_fp": COST_FP,
                "valid_start": str(VALID_START),
                "test_start": str(TEST_START),
                "calibration_method": cal["method"],
                "n_features": len(exp["features"]),
                **data_window(result["splits"]),
                **{
                    f"model_{k}": v for k, v in final_step.get_params().items() if k in MODEL_PARAMS
                },
            }
        )
        for model, row in result["validation"].items():
            mlflow.log_metrics(
                {f"valid_{model}_pr_auc": row["pr_auc"], f"valid_{model}_cost": row["cost"]}
            )
        for model, row in result["test"].items():
            mlflow.log_metrics(
                {f"test_{model}_pr_auc": row["pr_auc"], f"test_{model}_cost": row["cost"]}
            )
        t = cal["test"]
        mlflow.log_metrics(
            {
                f"test_{k}": t[k]
                for k in (
                    "brier_before",
                    "brier_after",
                    "brier_fraud_rate_only",
                    "ece_before",
                    "ece_after",
                    "cost",
                    "cost_if_flag_nothing",
                )
            }
        )
        mlflow.log_metric("calibrated_threshold", cal["threshold"])

        reliability_plot(t["reliability_before"], t["reliability_after"], tmp / "reliability.png")
        exp["explanation"]["importance"].to_csv(tmp / "shap_importance.csv", header=["mean_abs"])
        (tmp / "example_reasons.json").write_text(
            json.dumps(exp["explanation"]["examples"], indent=2, default=str), encoding="utf-8"
        )
        for f in ("reliability.png", "shap_importance.csv", "example_reasons.json"):
            mlflow.log_artifact(str(tmp / f))

        sample = result["splits"]["test"][exp["features"]].head(5)
        mlflow.sklearn.log_model(
            exp["scorer"],
            name="model",
            input_example=sample,
            registered_model_name=REGISTERED_MODEL,
            skops_trusted_types=TRUSTED_TYPES,
        )
        return run.info.run_id
