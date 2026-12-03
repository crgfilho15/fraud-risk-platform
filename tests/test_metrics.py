"""Metric tests with tiny examples that can be checked by hand."""

import numpy as np
import pytest

from fraudrisk.models.metrics import pr_auc, recall_at_precision, threshold_by_cost, total_cost

# Scores sorted high to low: 0.9 (fraud), 0.8 (ok), 0.7 (fraud), 0.2 (ok), 0.1 (ok)
Y = np.array([1, 0, 1, 0, 0])
S = np.array([0.9, 0.8, 0.7, 0.2, 0.1])


def test_pr_auc_by_hand():
    # cut at 0.9: precision 1, recall 0.5; at 0.8: 0.5, 0.5; at 0.7: 2/3, 1.0
    # AP = 0.5 * 1 + 0 * 0.5 + 0.5 * (2/3) = 5/6
    assert pr_auc(Y, S) == pytest.approx(5 / 6)


def test_pr_auc_of_a_perfect_and_a_blind_model():
    assert pr_auc(Y, np.array([1.0, 0.1, 0.9, 0.2, 0.3])) == pytest.approx(1.0)
    assert pr_auc(Y, np.full(5, 0.5)) == pytest.approx(0.4)  # blind = fraud rate


def test_recall_at_precision():
    assert recall_at_precision(Y, S, 0.6) == (1.0, 0.7)  # cut at 0.7: precision 2/3
    assert recall_at_precision(Y, S, 0.9) == (0.5, 0.9)  # only the top row is that precise


def test_recall_at_precision_unreachable():
    y = np.array([0, 0, 1])
    s = np.array([0.9, 0.8, 0.1])  # the fraud has the lowest score
    assert recall_at_precision(y, s, 0.9) == (0.0, float("inf"))


def test_threshold_by_cost_when_missing_fraud_is_expensive():
    # cuts cost: none 20, k=1 10, k=2 11, k=3 1, k=4 2, k=5 3  (cost_fn=10, cost_fp=1)
    assert threshold_by_cost(Y, S, cost_fn=10, cost_fp=1) == (0.7, 1.0)


def test_threshold_by_cost_when_false_alarms_are_expensive():
    # cost_fn=1, cost_fp=10: none 2, k=1 1, k=2 11, k=3 10, ... so flag only the top row
    assert threshold_by_cost(Y, S, cost_fn=1, cost_fp=10) == (0.9, 1.0)


def test_threshold_by_cost_flags_nothing_when_that_is_cheapest():
    y = np.array([0, 0, 0, 1])
    s = np.array([0.9, 0.8, 0.7, 0.1])
    threshold, cost = threshold_by_cost(y, s, cost_fn=1, cost_fp=10)
    assert threshold == float("inf") and cost == 1.0


def test_ties_are_not_split():
    y = np.array([1, 0])
    s = np.array([0.5, 0.5])  # same score: we cannot flag only the fraud
    assert recall_at_precision(y, s, 0.4) == (1.0, 0.5)  # both flagged: precision 0.5
    assert recall_at_precision(y, s, 0.9) == (0.0, float("inf"))


def test_total_cost_with_a_fixed_threshold():
    # threshold 0.75 flags rows 0.9 (fraud) and 0.8 (ok): one miss (0.7) and one false alarm
    assert total_cost(Y, S, 0.75, cost_fn=10, cost_fp=1) == 11.0


def test_recall_at_precision_needs_positives():
    with pytest.raises(ValueError, match="no positive"):
        recall_at_precision(np.array([0, 0]), np.array([0.1, 0.2]), 0.5)
