"""Temporal split tests (pure, no database) and a check that FEATURES exist in the table."""

import os

import pandas as pd
import psycopg
import pytest

from fraudrisk.config import load_db_config
from fraudrisk.data.load import apply_migrations
from fraudrisk.models.dataset import FEATURES, LABEL, temporal_split

V = pd.Timestamp("2026-02-20")
T = pd.Timestamp("2026-03-12")


def make_df():
    days = pd.date_range("2026-01-01", "2026-03-31", freq="12h")
    # a few frauds in every part so each side has both classes
    return pd.DataFrame({"timestamp": days, LABEL: [i % 10 == 0 for i in range(len(days))]})


def test_parts_are_ordered_in_time_and_do_not_overlap():
    train, valid, test = temporal_split(make_df(), V, T)
    assert train["timestamp"].max() < V <= valid["timestamp"].min()
    assert valid["timestamp"].max() < T <= test["timestamp"].min()


def test_no_row_is_lost_or_duplicated():
    df = make_df()
    train, valid, test = temporal_split(df, V, T)
    assert len(train) + len(valid) + len(test) == len(df)


def test_a_row_exactly_on_the_boundary_goes_to_the_later_part():
    df = make_df()
    train, valid, test = temporal_split(df, V, T)
    assert V in set(valid["timestamp"]) and V not in set(train["timestamp"])
    assert T in set(test["timestamp"]) and T not in set(valid["timestamp"])


def test_split_does_not_shuffle():
    for part in temporal_split(make_df(), V, T):
        assert part["timestamp"].is_monotonic_increasing


def test_one_class_in_a_part_fails_loudly():
    df = make_df()
    df.loc[df["timestamp"] >= T, LABEL] = False
    with pytest.raises(ValueError, match="test set has only one class"):
        temporal_split(df, V, T)


def test_empty_part_fails_loudly():
    with pytest.raises(ValueError, match="empty"):
        temporal_split(make_df(), V, pd.Timestamp("2027-01-01"))


def test_bad_order_of_cutoffs_fails():
    with pytest.raises(ValueError, match="earlier"):
        temporal_split(make_df(), T, V)


def test_label_identifier_and_timestamp_are_not_features():
    assert not {LABEL, "transaction_id", "timestamp"} & set(FEATURES)


@pytest.mark.skipif(
    not all(k in os.environ for k in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB")),
    reason="POSTGRES_* variables not set",
)
def test_every_feature_column_exists_in_the_table():
    with psycopg.connect(load_db_config().dsn) as conn:
        apply_migrations(conn)
        rows = conn.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'features' AND table_name = 'transaction_features'"
        ).fetchall()
    assert set(FEATURES) <= {r[0] for r in rows}
