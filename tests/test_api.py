"""API tests. They use a tiny model trained on made-up data, so no MLflow and no database."""

import time

import numpy as np
import pytest
import skops.io
from fastapi.testclient import TestClient
from mlflow import MlflowClient
from model_data import make_df
from skops.io.exceptions import UntrustedTypesFoundException

from fraudrisk.api.main import create_app
from fraudrisk.api.schemas import TransactionFeatures
from fraudrisk.api.service import ScoringService, _json_safe, load_registered_model
from fraudrisk.models.calibration import CalibratedScorer, fit_calibrator
from fraudrisk.models.dataset import FEATURES, LABEL
from fraudrisk.models.estimators import gradient_boosting
from fraudrisk.models.tracking import TRUSTED_TYPES

THRESHOLD = 0.2

NORMAL = {
    "amount": 25.0,
    "card_cnt_1h": 1,
    "card_cnt_24h": 2,
    "card_cnt_7d": 6,
    "card_sum_1h": 25.0,
    "card_sum_24h": 60.0,
    "card_sum_7d": 150.0,
    "device_cnt_1h": 1,
    "device_cnt_24h": 2,
    "device_cnt_7d": 6,
    "merchant_cnt_24h": 1,
    "merchant_cnt_7d": 1,
    "merchant_cards_24h": 1,
    "merchant_cards_7d": 1,
    "amount_vs_card_avg_7d": 1.0,
    "merchant_category": "grocery",
    "country": "PT",
}
# In make_df, fraud means card_cnt_1h about 5 and an amount ratio about 4 times higher.
FRAUD = {**NORMAL, "card_cnt_1h": 6, "amount_vs_card_avg_7d": 6.0}


@pytest.fixture(scope="module")
def client():
    df = make_df()
    model = gradient_boosting().fit(df[FEATURES], df[LABEL])
    calibrator = fit_calibrator("platt", model.predict_proba(df[FEATURES])[:, 1], df[LABEL])
    service = ScoringService.from_scorer(
        CalibratedScorer(model, calibrator), THRESHOLD, "fraud-test", "7"
    )
    with TestClient(create_app(loader=lambda: service)) as c:  # `with` runs the startup
        yield c


def test_schema_fields_are_exactly_the_model_features():
    # If someone adds a feature to the model and forgets the API (or the reverse), this fails.
    assert set(TransactionFeatures.model_fields) == set(FEATURES)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "model_name": "fraud-test", "model_version": "7"}


def test_score_returns_probability_reasons_and_version(client):
    r = client.post("/score", json=FRAUD)
    assert r.status_code == 200
    body = r.json()
    assert 0 <= body["probability"] <= 1
    assert body["model_version"] == "7"
    assert body["threshold"] == THRESHOLD
    assert 1 <= len(body["reasons"]) <= 3
    assert {r["feature"] for r in body["reasons"]} & {"card_cnt_1h", "amount_vs_card_avg_7d"}


def test_fraud_scores_higher_and_is_flagged_normal_is_not(client):
    fraud = client.post("/score", json=FRAUD).json()
    normal = client.post("/score", json=NORMAL).json()
    assert fraud["probability"] > normal["probability"]
    assert fraud["flagged"] is True
    assert normal["flagged"] is False


def test_first_transaction_of_a_card_with_null_ratio_is_accepted(client):
    r = client.post("/score", json={**NORMAL, "amount_vs_card_avg_7d": None})
    assert r.status_code == 200


def test_an_unseen_category_is_rejected_not_guessed(client):
    assert client.post("/score", json={**NORMAL, "country": "XX"}).status_code == 422


@pytest.mark.parametrize(
    "bad",
    [
        {"card_cnt_1h": -1},  # negative count
        {"amount": 0},  # amount must be positive
        {"amount": "abc"},  # wrong type
        {"unknown_field": 1},  # extra field (maybe a typo)
    ],
)
def test_invalid_input_gets_422(client, bad):
    assert client.post("/score", json={**NORMAL, **bad}).status_code == 422


def test_missing_field_gets_422(client):
    body = {k: v for k, v in NORMAL.items() if k != "amount"}
    assert client.post("/score", json=body).status_code == 422


def test_latency_sanity(client):
    # Not a benchmark: a generous bound that catches a disaster (e.g. the model being reloaded
    # or SHAP being rebuilt on every request). Normal answers take a few tens of milliseconds.
    client.post("/score", json=FRAUD)  # warm-up
    times = []
    for _ in range(20):
        start = time.perf_counter()
        assert client.post("/score", json=FRAUD).status_code == 200
        times.append(time.perf_counter() - start)
    assert sorted(times)[len(times) // 2] < 0.5  # median under 500 ms


# --- model loading and helpers (the parts the HTTP tests do not reach) ---


def test_trusted_types_cover_a_real_model_file(tmp_path):
    # If a new class ends up inside the model (or a library changes its internals), loading with
    # our allow-list fails HERE and not on startup in production.
    df = make_df()
    model = gradient_boosting().fit(df[FEATURES], df[LABEL])
    calibrator = fit_calibrator("platt", model.predict_proba(df[FEATURES])[:, 1], df[LABEL])
    scorer = CalibratedScorer(model, calibrator)
    path = tmp_path / "model.skops"
    skops.io.dump(scorer, path)
    loaded = skops.io.load(path, trusted=TRUSTED_TYPES)
    sample = df[FEATURES].head(20)
    assert np.allclose(loaded.predict_proba(sample), scorer.predict_proba(sample))


def test_a_type_outside_our_list_is_refused(tmp_path):
    path = tmp_path / "other.skops"
    skops.io.dump(CalibratedScorer(None, None), path)
    with pytest.raises(UntrustedTypesFoundException):
        skops.io.load(path, trusted=[])


def test_startup_fails_clearly_when_no_model_is_registered(monkeypatch):
    monkeypatch.setattr(MlflowClient, "search_model_versions", lambda *a, **k: [])
    with pytest.raises(RuntimeError, match="No registered model"):
        load_registered_model()


def test_json_safe_turns_nan_and_numpy_into_plain_values():
    nan_reason = {"feature": "amount_vs_card_avg_7d", "value": float("nan"), "contribution": 1.0}
    assert _json_safe(nan_reason)["value"] is None
    number = {"feature": "amount", "value": np.float64(9.5), "contribution": 1.0}
    assert type(_json_safe(number)["value"]) is float
    category = {"feature": "country", "value": np.str_("PT"), "contribution": 1.0}
    assert type(_json_safe(category)["value"]) is str
