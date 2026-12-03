"""SHAP tests: the reasons must add up to the model score and point at the real signal."""

import numpy as np
from model_data import make_df

from fraudrisk.models.dataset import FEATURES, LABEL
from fraudrisk.models.estimators import gradient_boosting
from fraudrisk.models.explain import build_explainer, global_importance, shap_values, top_reasons


def fitted():
    df = make_df()
    return gradient_boosting().fit(df[FEATURES], df[LABEL]), df


def test_contributions_plus_base_equal_the_model_margin():
    model, df = fitted()
    sample = df.head(200)
    values, base = shap_values(model, build_explainer(model), sample)
    margin = model.named_steps["model"].decision_function(
        model.named_steps["pre"].transform(sample[FEATURES])
    )
    assert values.shape == (200, len(FEATURES))
    assert np.allclose(values.sum(axis=1) + base, margin, atol=1e-6)


def test_top_reasons_are_positive_sorted_and_at_most_k():
    model, df = fitted()
    sample = df.head(100)
    values, _ = shap_values(model, build_explainer(model), sample)
    for reasons in top_reasons(values, sample, k=3):
        assert len(reasons) <= 3
        contributions = [r["contribution"] for r in reasons]
        assert all(c > 0 for c in contributions)
        assert contributions == sorted(contributions, reverse=True)


def test_reasons_for_a_clear_fraud_point_at_the_signal_that_made_it():
    model, df = fitted()  # in make_df, fraud means card_cnt_1h +4 and amount ratio x4
    fraud = df[df[LABEL]].head(30)
    values, _ = shap_values(model, build_explainer(model), fraud)
    hits = sum(
        bool({"card_cnt_1h", "amount_vs_card_avg_7d"} & {r["feature"] for r in reasons})
        for reasons in top_reasons(values, fraud, k=3)
    )
    assert hits >= 27  # nearly every fraud names at least one of the two real signals


def test_global_importance_ranks_the_real_signal_on_top():
    model, df = fitted()
    values, _ = shap_values(model, build_explainer(model), df.head(500))
    assert set(global_importance(values).index[:2]) == {"card_cnt_1h", "amount_vs_card_avg_7d"}
