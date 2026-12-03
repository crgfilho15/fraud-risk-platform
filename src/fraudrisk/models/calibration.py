"""Calibration: make a score mean what it says.

A model with class_weight="balanced" ranks well but its scores are NOT probabilities: it
pretends fraud is as common as legit, so it over-states risk. If the API says "0.40" it should
mean "about 40 in 100 such transactions are fraud". Calibration is a small second model that
maps the raw score to that frequency.

Rules that keep this honest:
- the calibrator is fitted on VALIDATION only (never on train: the model already saw those
  rows and is over-confident on them; never on test: that is for reporting);
- the method (Platt or isotonic) is chosen by fitting on the first half of validation and
  measuring the Brier score on the second half (time order is kept);
- calibration is monotonic, so it does not change the ranking (PR-AUC stays the same, apart
  from ties). It only changes what the number means.
"""

from dataclasses import dataclass

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss

METHODS = ("platt", "isotonic")
_EPS = 1e-6

# Fraud is rare, so most scores are small: fine bins at the bottom, wide ones at the top.
RELIABILITY_EDGES = (0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0 + 1e-9)


def brier(y: np.ndarray, p: np.ndarray) -> float:
    """Mean squared error between probability and outcome (0 is perfect; lower is better).

    Compare it with the "always say the fraud rate" model: rate * (1 - rate).
    """
    return float(brier_score_loss(y, p))


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, _EPS, 1 - _EPS)
    return np.log(p / (1 - p))


@dataclass
class Calibrator:
    """A fitted score -> probability map. Plain object, so it can be pickled and shipped."""

    method: str
    model: object

    def __call__(self, score: np.ndarray) -> np.ndarray:
        score = np.asarray(score, dtype=float)
        if self.method == "platt":
            return self.model.predict_proba(_logit(score).reshape(-1, 1))[:, 1]
        return self.model.predict(score)


def fit_calibrator(method: str, score: np.ndarray, y: np.ndarray) -> Calibrator:
    """Fit one calibrator on (score, y). The caller decides which rows these are."""
    y = np.asarray(y).astype(int)
    if y.min() == y.max():
        raise ValueError("cannot calibrate with only one class")
    if method == "platt":
        # A sigmoid on the logit of the score: two numbers (slope and shift). Smooth, stable.
        model = LogisticRegression(C=1e6, max_iter=1000)
        model.fit(_logit(np.asarray(score, dtype=float)).reshape(-1, 1), y)
    elif method == "isotonic":
        # A staircase that only goes up: flexible, but needs many frauds to avoid over-fitting.
        model = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
        model.fit(np.asarray(score, dtype=float), y)
    else:
        raise ValueError(f"unknown method {method!r}; use one of {METHODS}")
    return Calibrator(method, model)


def choose_method(y: np.ndarray, score: np.ndarray) -> tuple[str, dict[str, float]]:
    """Pick Platt or isotonic using validation only.

    `y` and `score` must be in time order. Fit on the first half, measure Brier on the second.
    Returns the best method and the Brier of every option (including "none").
    """
    y = np.asarray(y).astype(int)
    score = np.asarray(score, dtype=float)
    half = len(y) // 2
    first, second = slice(0, half), slice(half, None)
    if y[first].min() == y[first].max() or y[second].min() == y[second].max():
        raise ValueError("each half of validation needs both classes to choose a method")
    briers = {"none": brier(y[second], score[second])}
    for method in METHODS:
        cal = fit_calibrator(method, score[first], y[first])
        briers[method] = brier(y[second], cal(score[second]))
    best = min(METHODS, key=lambda m: briers[m])
    return best, briers


def reliability_table(y: np.ndarray, p: np.ndarray, edges=RELIABILITY_EDGES) -> list[dict]:
    """For each score band: how many rows, the mean predicted value and the real fraud share.

    A calibrated model has mean_predicted close to observed in every band.
    """
    y = np.asarray(y).astype(int)
    p = np.asarray(p, dtype=float)
    rows = []
    for low, high in zip(edges[:-1], edges[1:], strict=True):
        inside = (p >= low) & (p < high)
        n = int(inside.sum())
        if n == 0:
            continue
        rows.append(
            {
                "low": low,
                "high": min(high, 1.0),
                "n": n,
                "mean_predicted": float(p[inside].mean()),
                "observed": float(y[inside].mean()),
            }
        )
    return rows


def expected_calibration_error(y: np.ndarray, p: np.ndarray) -> float:
    """Average gap between predicted and observed per band, weighted by band size."""
    table = reliability_table(y, p)
    total = sum(r["n"] for r in table)
    return float(sum(r["n"] * abs(r["mean_predicted"] - r["observed"]) for r in table) / total)


class CalibratedScorer:
    """Model + calibrator in one object with `predict_proba`, so the API loads a single thing."""

    def __init__(self, model, calibrator: Calibrator):
        self.model = model
        self.calibrator = calibrator

    def predict(self, X) -> np.ndarray:
        """Calibrated fraud probability per row. MLflow needs `predict` to load the model."""
        return self.predict_proba(X)[:, 1]

    def predict_proba(self, X) -> np.ndarray:
        p = self.calibrator(self.model.predict_proba(X)[:, 1])
        return np.column_stack([1 - p, p])
