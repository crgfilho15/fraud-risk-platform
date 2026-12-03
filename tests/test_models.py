"""Model tests on a small made-up table (no database needed)."""

import numpy as np
import pandas as pd
import pytest

from fraudrisk.models.dataset import (
    CATEGORICAL_FEATURES,
    FEATURES,
    LABEL,
    NUMERIC_FEATURES,
    VALID_START,
)
from fraudrisk.models.estimators import gradient_boosting, logistic_regression, rule_score
from fraudrisk.models.metrics import pr_auc
from fraudrisk.models.train import run


def make_df(n=3000, seed=0):
    """Rows spread over Jan to Mar. Fraud is clearly tied to card_cnt_1h and amount ratio."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({c: rng.poisson(1.0, n).astype(float) for c in NUMERIC_FEATURES})
    df["amount_vs_card_avg_7d"] = rng.uniform(0.5, 2.0, n)
    fraud = rng.random(n) < 0.06
    df.loc[fraud, "card_cnt_1h"] += 4
    df.loc[fraud, "amount_vs_card_avg_7d"] *= 4
    df["merchant_category"] = rng.choice(["grocery", "fuel", "travel"], n)
    df["country"] = rng.choice(["PT", "ES", "FR"], n)
    df[LABEL] = fraud
    df["timestamp"] = pd.date_range("2026-01-01", "2026-03-31", periods=n)
    df.loc[rng.random(n) < 0.1, "amount_vs_card_avg_7d"] = np.nan  # missing values happen
    return df


@pytest.mark.parametrize("build", [logistic_regression, gradient_boosting])
def test_model_learns_a_clear_signal_and_returns_probabilities(build):
    df = make_df()
    model = build().fit(df[FEATURES], df[LABEL])
    proba = model.predict_proba(df[FEATURES])[:, 1]
    assert proba.shape == (len(df),)
    assert ((proba >= 0) & (proba <= 1)).all()
    assert pr_auc(df[LABEL].to_numpy(), proba) > 0.9


@pytest.mark.parametrize("build", [logistic_regression, gradient_boosting])
def test_same_seed_gives_the_same_scores(build):
    df = make_df()
    first = build().fit(df[FEATURES], df[LABEL]).predict_proba(df[FEATURES])
    second = build().fit(df[FEATURES], df[LABEL]).predict_proba(df[FEATURES])
    assert np.array_equal(first, second)


@pytest.mark.parametrize("build", [logistic_regression, gradient_boosting])
def test_unseen_category_at_scoring_time_does_not_crash(build):
    df = make_df()
    model = build().fit(df[FEATURES], df[LABEL])
    new = df[FEATURES].head(5).copy()
    new["country"] = "XX"  # a country never seen in training
    new["merchant_category"] = "casino"
    assert model.predict_proba(new).shape == (5, 2)


def test_rule_score_grows_with_each_warning_sign_and_handles_missing():
    base = pd.DataFrame(
        {
            "card_cnt_1h": [0, 5],
            "device_cnt_1h": [0, 0],
            "amount_vs_card_avg_7d": [np.nan, np.nan],
            "merchant_cards_24h": [0, 0],
        }
    )
    score = rule_score(base)
    assert score[1] > score[0]
    assert not np.isnan(score).any()
    worst = pd.DataFrame(
        {
            "card_cnt_1h": [99],
            "device_cnt_1h": [99],
            "amount_vs_card_avg_7d": [999.0],
            "merchant_cards_24h": [99],
        }
    )
    assert rule_score(worst)[0] == pytest.approx(4.0)  # every sign is capped at 1


def test_run_uses_validation_to_choose_and_test_only_to_report():
    result = run(make_df())
    assert set(result["validation"]) == {"rule", "logistic_regression", "gradient_boosting"}
    assert result["chosen"] in result["validation"]
    best = max(result["validation"], key=lambda m: result["validation"][m]["pr_auc"])
    assert result["chosen"] == best
    for model, on_test in result["test"].items():
        # the threshold on test is the one chosen on validation, never re-chosen on test
        assert on_test["threshold"] == result["validation"][model]["threshold"]


def test_run_does_not_use_rows_after_the_validation_start_for_training(monkeypatch):
    """The learned models must be fitted on the train part only."""
    seen = {}
    from fraudrisk.models import train as train_module

    original = train_module.score_models

    def spy(train, others):
        seen["max_train_ts"] = train["timestamp"].max()
        return original(train, others)

    monkeypatch.setattr(train_module, "score_models", spy)
    run(make_df())
    assert seen["max_train_ts"] < VALID_START


def test_categorical_and_numeric_feature_lists_do_not_overlap():
    assert not set(NUMERIC_FEATURES) & set(CATEGORICAL_FEATURES)
