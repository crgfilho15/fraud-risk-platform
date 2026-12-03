"""One full experiment: train, choose, calibrate, explain, log, register.

Order of work (same rule as train.py, extended):
1. fit on TRAIN; choose the model on VALIDATION (PR-AUC) among the learned models;
2. choose the calibration method and fit the calibrator on VALIDATION;
3. pick the cost threshold on VALIDATION, on the calibrated probabilities;
4. look at TEST once: PR-AUC, calibration before/after, cost with that threshold, SHAP.

Usage: python -m fraudrisk.models.experiment
"""

import logging

import numpy as np
import pandas as pd
import psycopg

from fraudrisk.config import load_db_config
from fraudrisk.models.calibration import (
    CalibratedScorer,
    brier,
    choose_method,
    expected_calibration_error,
    fit_calibrator,
    reliability_table,
)
from fraudrisk.models.dataset import FEATURES, LABEL, load_features
from fraudrisk.models.explain import build_explainer, global_importance, shap_values, top_reasons
from fraudrisk.models.metrics import pr_auc, threshold_by_cost, total_cost
from fraudrisk.models.train import COST_FN, COST_FP, run

logger = logging.getLogger(__name__)

EXAMPLES = 5


def pick_learned_model(result: dict) -> str:
    """Best learned model by validation PR-AUC. The hand-written rule cannot be registered."""
    learned = {m: r for m, r in result["validation"].items() if m in result["models"]}
    return max(learned, key=lambda m: learned[m]["pr_auc"])


def calibrate_on_validation(y_valid, s_valid, y_test, s_test) -> dict:
    """Choose the method and fit the calibrator on validation; measure on test once."""
    method, briers = choose_method(y_valid, s_valid)
    calibrator = fit_calibrator(method, s_valid, y_valid)
    p_valid, p_test = calibrator(s_valid), calibrator(s_test)
    threshold, _ = threshold_by_cost(y_valid, p_valid, COST_FN, COST_FP)
    rate = float(np.mean(y_test))
    return {
        "method": method,
        "validation_briers": briers,
        "calibrator": calibrator,
        "threshold": threshold,
        "test": {
            "brier_before": brier(y_test, s_test),
            "brier_after": brier(y_test, p_test),
            "brier_fraud_rate_only": rate * (1 - rate),
            "ece_before": expected_calibration_error(y_test, s_test),
            "ece_after": expected_calibration_error(y_test, p_test),
            "reliability_before": reliability_table(y_test, s_test),
            "reliability_after": reliability_table(y_test, p_test),
            "pr_auc_before": pr_auc(y_test, s_test),
            "pr_auc_after": pr_auc(y_test, p_test),
            "cost": total_cost(y_test, p_test, threshold, COST_FN, COST_FP),
            "cost_if_flag_nothing": COST_FN * float(np.sum(y_test)),
        },
    }


def explain_test(pipeline, test: pd.DataFrame, scores: np.ndarray) -> dict:
    """SHAP on the test rows: global importance and the top reasons for the riskiest rows."""
    values, base = shap_values(pipeline, build_explainer(pipeline), test)
    riskiest = np.argsort(-scores)[:EXAMPLES]
    examples = top_reasons(values[riskiest], test.iloc[riskiest])
    return {
        "importance": global_importance(values),
        "examples": [
            {"is_fraud": bool(test[LABEL].iloc[i]), "score": float(scores[i]), "reasons": r}
            for i, r in zip(riskiest, examples, strict=True)
        ],
        "base_value": base,
    }


def run_experiment(df: pd.DataFrame) -> dict:
    result = run(df)
    name = pick_learned_model(result)
    splits = result["splits"]
    y_valid = splits["validation"][LABEL].to_numpy()
    y_test = splits["test"][LABEL].to_numpy()
    s_valid = result["scores"][name]["validation"]
    s_test = result["scores"][name]["test"]
    calibration = calibrate_on_validation(y_valid, s_valid, y_test, s_test)
    scorer = CalibratedScorer(result["models"][name], calibration["calibrator"])
    explanation = explain_test(result["models"][name], splits["test"], s_test)
    return {
        "result": result,
        "model_name": name,
        "calibration": calibration,
        "scorer": scorer,
        "explanation": explanation,
        "features": FEATURES,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    from fraudrisk.models.tracking import log_experiment  # MLflow is imported only here

    with psycopg.connect(load_db_config().dsn) as conn:
        df = load_features(conn)
    exp = run_experiment(df)
    run_id = log_experiment(exp)
    t = exp["calibration"]["test"]
    logger.info(
        "chosen model: %s (calibration: %s)", exp["model_name"], exp["calibration"]["method"]
    )
    logger.info("test Brier before %.4f, after %.4f", t["brier_before"], t["brier_after"])
    logger.info("test ECE before %.4f, after %.4f", t["ece_before"], t["ece_after"])
    logger.info("MLflow run id: %s", run_id)


if __name__ == "__main__":
    main()
