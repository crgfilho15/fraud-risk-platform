import pandas as pd
import pytest

from fraudrisk.data.generator import OUTPUT_COLUMNS, GeneratorConfig, generate
from fraudrisk.data.patterns import PATTERNS

SMALL = GeneratorConfig(seed=7, n_customers=500, n_merchants=100, days=60)


@pytest.fixture(scope="module")
def df() -> pd.DataFrame:
    return generate(SMALL)


def test_same_seed_gives_same_data(df):
    pd.testing.assert_frame_equal(df, generate(SMALL))


def test_different_seed_gives_different_data(df):
    other = generate(GeneratorConfig(seed=8, n_customers=500, n_merchants=100, days=60))
    assert not df.equals(other)


def test_schema_and_basic_integrity(df):
    assert list(df.columns) == OUTPUT_COLUMNS
    assert df["transaction_id"].is_unique
    assert df["timestamp"].is_monotonic_increasing
    assert (df["amount"] > 0).all()
    assert df["timestamp"].min() >= SMALL.start
    assert df["timestamp"].max() < SMALL.start + pd.Timedelta(days=SMALL.days)
    assert df[["customer_id", "card_id", "device_id", "merchant_id", "country"]].notna().all().all()


def test_fraud_rate_is_close_to_target(df):
    assert 0.010 <= df["is_fraud"].mean() <= 0.020


def test_every_pattern_is_present_and_legit_rows_have_no_pattern(df):
    fraud = df[df["is_fraud"]]
    assert set(fraud["fraud_pattern"]) == set(PATTERNS)
    assert df.loc[~df["is_fraud"], "fraud_pattern"].isna().all()


def test_card_testing_is_a_short_burst_of_small_amounts(df):
    rows = df[df["fraud_pattern"] == "card_testing"]
    assert (rows["amount"] <= 5.0).all()
    for _, burst in rows.groupby("device_id"):
        assert 5 <= len(burst) <= 15
        assert burst["timestamp"].max() - burst["timestamp"].min() <= pd.Timedelta(minutes=10)
        assert burst["card_id"].nunique() == 1


def test_account_takeover_uses_a_new_device_within_one_hour(df):
    rows = df[df["fraud_pattern"] == "account_takeover"]
    assert rows["device_id"].str.startswith("dev_fraud_").all()
    for _, incident in rows.groupby("device_id"):
        assert 2 <= len(incident) <= 4
        assert incident["timestamp"].max() - incident["timestamp"].min() <= pd.Timedelta(hours=1)


def test_mule_ring_looks_normal_per_card_but_converges_on_few_merchants(df):
    rows = df[df["fraud_pattern"] == "mule_ring"]
    assert rows["device_id"].str.endswith("_a").all()  # the card's own device
    assert rows["amount"].between(150, 900).all()
    cards_per_merchant = rows.groupby("merchant_id")["card_id"].nunique()
    assert cards_per_merchant.max() >= 3


def test_unusual_geo_amount_is_a_single_transaction_on_own_device(df):
    rows = df[df["fraud_pattern"] == "unusual_geo_amount"]
    assert len(rows) > 0
    assert rows["device_id"].str.endswith("_a").all()


@pytest.mark.parametrize(
    "bad",
    [
        {"days": 5},
        {"n_customers": 5},
        {"fraud_rate": 0.0},
        {"fraud_rate": 0.5},
        {"tx_per_customer_per_day": 0},
    ],
)
def test_invalid_config_fails_loudly(bad):
    with pytest.raises(ValueError):
        generate(GeneratorConfig(**bad))
