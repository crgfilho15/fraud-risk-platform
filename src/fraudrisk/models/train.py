"""Compare the rule, logistic regression and gradient boosting on a temporal split.

Order of work (this is what keeps the final number honest):
1. fit on TRAIN;
2. score VALIDATION: pick the threshold and the model here;
3. score TEST once, with the threshold already chosen. Never tune on it.

Usage: python -m fraudrisk.models.train
"""

import logging

import numpy as np
import pandas as pd
import psycopg

from fraudrisk.config import load_db_config
from fraudrisk.models.dataset import FEATURES, LABEL, load_features, temporal_split
from fraudrisk.models.estimators import gradient_boosting, logistic_regression, rule_score
from fraudrisk.models.metrics import pr_auc, recall_at_precision, threshold_by_cost, total_cost

logger = logging.getLogger(__name__)

# Assumption, not a fact: a missed fraud costs 10 times a false alarm (relative units).
COST_FN = 10.0
COST_FP = 1.0
PRECISIONS = (0.5, 0.8)


def score_models(
    train: pd.DataFrame, others: dict[str, pd.DataFrame]
) -> tuple[dict[str, dict], dict]:
    """Fit the learned models on train.

    Returns ({model: {split_name: score array}}, {model_name: fitted pipeline}).
    """
    models = {
        "logistic_regression": logistic_regression(),
        "gradient_boosting": gradient_boosting(),
    }
    scores = {"rule": {name: rule_score(df) for name, df in others.items()}}
    for name, model in models.items():
        model.fit(train[FEATURES], train[LABEL])
        scores[name] = {
            split: model.predict_proba(df[FEATURES])[:, 1] for split, df in others.items()
        }
    return scores, models


def evaluate(y: np.ndarray, score: np.ndarray, threshold: float | None = None) -> dict:
    """Metrics for one model on one split. If no threshold is given, choose it by cost here."""
    result = {"pr_auc": pr_auc(y, score), "fraud_rate": float(np.mean(y))}
    for p in PRECISIONS:
        result[f"recall_at_precision_{p}"] = recall_at_precision(y, score, p)[0]
    if threshold is None:
        threshold, cost = threshold_by_cost(y, score, COST_FN, COST_FP)
    else:
        cost = total_cost(y, score, threshold, COST_FN, COST_FP)
    result.update(threshold=threshold, cost=cost, cost_if_flag_nothing=COST_FN * float(np.sum(y)))
    return result


def run(df: pd.DataFrame) -> dict:
    train, valid, test = temporal_split(df)
    scores, models = score_models(train, {"validation": valid, "test": test})
    y_valid, y_test = valid[LABEL].to_numpy(), test[LABEL].to_numpy()

    validation = {m: evaluate(y_valid, s["validation"]) for m, s in scores.items()}
    chosen = max(validation, key=lambda m: validation[m]["pr_auc"])  # decided on validation only
    # Test, once: each model uses the threshold it chose on validation.
    test_result = {
        m: evaluate(y_test, scores[m]["test"], threshold=validation[m]["threshold"]) for m in scores
    }
    return {
        "validation": validation,
        "test": test_result,
        "chosen": chosen,
        "scores": scores,  # raw scores per model and split, for calibration and logging
        "models": models,  # fitted pipelines (the rule has none)
        "splits": {"train": train, "validation": valid, "test": test},
    }


def format_table(title: str, rows: dict[str, dict]) -> str:
    lines = [
        title,
        f"{'model':22} {'PR-AUC':>7} {'R@P0.5':>7} {'R@P0.8':>7} {'cost':>8} {'nothing':>8}",
    ]
    for m, r in rows.items():
        lines.append(
            f"{m:22} {r['pr_auc']:7.3f} {r['recall_at_precision_0.5']:7.3f} "
            f"{r['recall_at_precision_0.8']:7.3f} {r['cost']:8.0f} {r['cost_if_flag_nothing']:8.0f}"
        )
    rate = next(iter(rows.values()))["fraud_rate"]
    lines.append(f"(fraud rate {rate:.2%}; a blind model has PR-AUC equal to the fraud rate)")
    return "\n".join(lines)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    with psycopg.connect(load_db_config().dsn) as conn:
        df = load_features(conn)
    result = run(df)
    print(format_table("VALIDATION (used to choose)", result["validation"]))
    print()
    print(format_table("TEST (looked at once)", result["test"]))
    print(f"\nchosen on validation PR-AUC: {result['chosen']}")


if __name__ == "__main__":
    main()
