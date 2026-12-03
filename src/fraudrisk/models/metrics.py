"""Metrics for a rare class (about 1.5 percent fraud). Accuracy is not used: a model that says
"never fraud" would already be 98.5 percent accurate and catch nothing.

All functions are pure: arrays in, numbers out. A "cut" means: flag the k highest scores as
fraud. Ties are never split, so we only cut where the next score is different.
"""

import numpy as np
from sklearn.metrics import average_precision_score


def pr_auc(y_true: np.ndarray, score: np.ndarray) -> float:
    """Area under the precision-recall curve (average precision). Baseline = fraud rate."""
    return float(average_precision_score(y_true, score))


def _cuts(y_true: np.ndarray, score: np.ndarray):
    """For every allowed cut: threshold, true positives and false positives when flagging
    all rows with score >= threshold."""
    y = np.asarray(y_true).astype(int)
    s = np.asarray(score, dtype=float)
    order = np.argsort(-s, kind="stable")
    y_sorted, s_sorted = y[order], s[order]
    tp = np.cumsum(y_sorted)
    fp = np.cumsum(1 - y_sorted)
    allowed = np.r_[s_sorted[1:] != s_sorted[:-1], True]  # last row of each group of ties
    return s_sorted[allowed], tp[allowed], fp[allowed], int(y.sum())


def recall_at_precision(
    y_true: np.ndarray, score: np.ndarray, min_precision: float
) -> tuple[float, float]:
    """Best recall reachable while keeping precision >= min_precision.

    Returns (recall, threshold). If no cut reaches the precision: (0.0, inf).
    """
    thresholds, tp, fp, positives = _cuts(y_true, score)
    if positives == 0:
        raise ValueError("no positive examples")
    precision = tp / (tp + fp)
    ok = precision >= min_precision
    if not ok.any():
        return 0.0, float("inf")
    recall = tp / positives
    best = np.flatnonzero(ok)[np.argmax(recall[ok])]
    return float(recall[best]), float(thresholds[best])


def threshold_by_cost(
    y_true: np.ndarray, score: np.ndarray, cost_fn: float, cost_fp: float
) -> tuple[float, float]:
    """Threshold with the lowest total cost: cost_fn per missed fraud + cost_fp per false alarm.

    Returns (threshold, total_cost). If flagging nothing is cheapest: (inf, cost).
    """
    thresholds, tp, fp, positives = _cuts(y_true, score)
    cost = cost_fn * (positives - tp) + cost_fp * fp
    flag_nothing = cost_fn * positives
    best = int(np.argmin(cost))
    if flag_nothing <= cost[best]:
        return float("inf"), float(flag_nothing)
    return float(thresholds[best]), float(cost[best])


def total_cost(
    y_true: np.ndarray, score: np.ndarray, threshold: float, cost_fn: float, cost_fp: float
) -> float:
    """Cost of a fixed threshold. Use the threshold chosen on validation to score the test."""
    y = np.asarray(y_true).astype(bool)
    flagged = np.asarray(score, dtype=float) >= threshold
    missed = int((y & ~flagged).sum())
    false_alarms = int((~y & flagged).sum())
    return float(cost_fn * missed + cost_fp * false_alarms)
