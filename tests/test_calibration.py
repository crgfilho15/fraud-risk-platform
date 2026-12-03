"""Calibration tests: pure functions on made-up scores, no database."""

import numpy as np
import pytest

from fraudrisk.models.calibration import (
    CalibratedScorer,
    brier,
    choose_method,
    expected_calibration_error,
    fit_calibrator,
    reliability_table,
)


def overconfident(n=6000, seed=0):
    """True fraud chance is p, but the score says something much higher (like class weights)."""
    rng = np.random.default_rng(seed)
    p = rng.beta(0.5, 8, n)
    y = rng.random(n) < p
    score = 1 / (1 + np.exp(-(np.log(p / (1 - p)) * 1.0 + 2.5)))  # shifted up: over-states risk
    return y.astype(int), score


@pytest.mark.parametrize("method", ["platt", "isotonic"])
def test_calibration_lowers_brier_and_error_on_overconfident_scores(method):
    y, s = overconfident()
    cal = fit_calibrator(method, s[:3000], y[:3000])
    p = cal(s[3000:])
    assert brier(y[3000:], p) < brier(y[3000:], s[3000:])
    assert expected_calibration_error(y[3000:], p) < expected_calibration_error(y[3000:], s[3000:])


@pytest.mark.parametrize("method", ["platt", "isotonic"])
def test_calibrated_values_are_probabilities_and_keep_the_order(method):
    y, s = overconfident()
    cal = fit_calibrator(method, s, y)
    grid = np.linspace(0, 1, 200)
    p = cal(grid)
    assert ((p >= 0) & (p <= 1)).all()
    assert (np.diff(p) >= -1e-12).all()  # never goes down: ranking is preserved


def test_calibrator_depends_only_on_the_rows_it_was_given():
    y, s = overconfident()
    first = fit_calibrator("platt", s[:3000], y[:3000])
    # changing rows that were NOT given to the fit cannot change the result
    y2 = y.copy()
    y2[3000:] = 1 - y2[3000:]
    second = fit_calibrator("platt", s[:3000], y2[:3000])
    grid = np.linspace(0.01, 0.99, 50)
    assert np.array_equal(first(grid), second(grid))


def test_choose_method_returns_a_known_method_and_all_briers():
    y, s = overconfident()
    method, briers = choose_method(y, s)
    assert method in {"platt", "isotonic"}
    assert set(briers) == {"none", "platt", "isotonic"}
    assert briers[method] < briers["none"]


def test_choose_method_uses_time_order_first_half_fits_second_half_scores():
    y, s = overconfident()
    _, briers = choose_method(y, s)
    half = len(y) // 2
    assert briers["none"] == pytest.approx(brier(y[half:], s[half:]))


def test_choose_method_fails_when_a_half_has_one_class():
    y = np.array([0] * 50 + [1, 0] * 25)
    with pytest.raises(ValueError, match="both classes"):
        choose_method(y, np.linspace(0, 1, 100))


def test_fit_fails_loudly_on_one_class_and_unknown_method():
    with pytest.raises(ValueError, match="one class"):
        fit_calibrator("platt", np.array([0.1, 0.2]), np.array([0, 0]))
    with pytest.raises(ValueError, match="unknown method"):
        fit_calibrator("magic", np.array([0.1, 0.2]), np.array([0, 1]))


def test_brier_by_hand():
    # errors: 0.1, 0.2, 0.0 -> (0.01 + 0.04 + 0) / 3
    assert brier(np.array([1, 0, 0]), np.array([0.9, 0.2, 0.0])) == pytest.approx(0.05 / 3)


def test_reliability_table_counts_every_row_once():
    y, s = overconfident()
    table = reliability_table(y, s)
    assert sum(r["n"] for r in table) == len(y)
    assert all(0 <= r["observed"] <= 1 for r in table)


def test_reliability_table_by_hand():
    y = np.array([1, 0, 0, 1])
    p = np.array([0.005, 0.005, 0.9, 0.95])
    table = reliability_table(y, p)
    assert [(r["n"], r["observed"]) for r in table] == [(2, 0.5), (2, 0.5)]


def test_scorer_returns_two_probability_columns():
    class Fake:
        def predict_proba(self, X):
            return np.array([[0.2, 0.8], [0.9, 0.1]])

    y, s = overconfident()
    scorer = CalibratedScorer(Fake(), fit_calibrator("platt", s, y))
    out = scorer.predict_proba(None)
    assert out.shape == (2, 2)
    assert np.allclose(out.sum(axis=1), 1.0)
    assert out[0, 1] > out[1, 1]
