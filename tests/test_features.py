"""Feature tests, including the no-future-leakage proof. Need Postgres (POSTGRES_* set)."""

import os

import pandas as pd
import psycopg
import pytest

from fraudrisk.config import load_db_config
from fraudrisk.data.generator import GeneratorConfig, generate
from fraudrisk.data.load import apply_migrations, load_transactions
from fraudrisk.data.staging import build_staging
from fraudrisk.features.build import build_features

REQUIRED = ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB")
pytestmark = pytest.mark.skipif(
    not all(k in os.environ for k in REQUIRED), reason="POSTGRES_* variables not set"
)

FEATURE_QUERY = "SELECT * FROM features.transaction_features ORDER BY transaction_id"


@pytest.fixture
def conn():
    with psycopg.connect(load_db_config().dsn) as c:
        apply_migrations(c)
        c.execute("TRUNCATE raw.transactions, staging.transactions, features.transaction_features")
        c.commit()
        yield c


def insert_staging(conn, rows):
    """rows: (id, timestamp, card, device, merchant, amount). Other columns get fixed values."""
    for tid, ts, card, device, merchant, amount in rows:
        conn.execute(
            "INSERT INTO staging.transactions VALUES (%s, %s, 'c1', %s, %s, %s, 'grocery', "
            "'PT', %s, false, NULL)",
            (tid, ts, card, device, merchant, amount),
        )
    conn.commit()


def features_of(conn, tid):
    cur = conn.execute(
        "SELECT * FROM features.transaction_features WHERE transaction_id = %s", (tid,)
    )
    cols = [d.name for d in cur.description]
    return dict(zip(cols, cur.fetchone(), strict=True))


def test_window_counts_and_sums_by_hand(conn):
    insert_staging(
        conn,
        [
            ("a", "2026-01-01 10:00", "cardA", "d1", "m1", 10),
            ("b", "2026-01-01 10:30", "cardA", "d1", "m1", 20),
            ("c", "2026-01-01 12:00", "cardA", "d2", "m1", 40),
            ("x", "2026-01-01 12:00", "cardB", "d3", "m2", 99),  # another card: must not count
        ],
    )
    build_features(conn)
    a, b, c = (features_of(conn, t) for t in "abc")
    assert (a["card_cnt_24h"], a["card_sum_24h"]) == (0, 0)  # first row: no past
    assert (b["card_cnt_1h"], b["card_sum_1h"]) == (1, 10)
    # "c" is 1.5 h after "b" and 2 h after "a": nothing in the last hour, two in 24 h
    assert (c["card_cnt_1h"], c["card_cnt_24h"], c["card_sum_24h"]) == (0, 2, 30)
    assert c["device_cnt_24h"] == 0  # device d2 is new


def test_old_rows_leave_the_window(conn):
    insert_staging(
        conn,
        [
            ("a", "2026-01-01 10:00", "cardA", "d1", "m1", 10),
            ("b", "2026-01-09 10:00", "cardA", "d1", "m1", 20),  # 8 days later
        ],
    )
    build_features(conn)
    assert features_of(conn, "b")["card_cnt_7d"] == 0


def test_same_timestamp_rows_do_not_count_each_other(conn):
    insert_staging(
        conn,
        [
            ("a", "2026-01-01 10:00", "cardA", "d1", "m1", 10),
            ("b", "2026-01-01 12:00", "cardA", "d1", "m1", 20),
            ("c", "2026-01-01 12:00", "cardA", "d1", "m1", 30),
        ],
    )
    build_features(conn)
    assert features_of(conn, "b")["card_cnt_24h"] == 1  # only "a"
    assert features_of(conn, "c")["card_cnt_24h"] == 1  # only "a", not "b"


def test_merchant_distinct_cards(conn):
    insert_staging(
        conn,
        [
            ("a", "2026-01-01 10:00", "cardA", "d1", "m1", 10),
            ("b", "2026-01-01 10:05", "cardB", "d2", "m1", 10),
            ("c", "2026-01-01 10:10", "cardA", "d1", "m1", 10),  # cardA again: still 2 distinct
            ("d", "2026-01-01 10:20", "cardC", "d3", "m1", 10),
        ],
    )
    build_features(conn)
    assert features_of(conn, "c")["merchant_cards_24h"] == 2
    assert features_of(conn, "d")["merchant_cards_24h"] == 2  # A and B (C itself is not counted)
    assert features_of(conn, "d")["merchant_cnt_24h"] == 3


def test_amount_ratio_is_null_without_history(conn):
    insert_staging(
        conn,
        [
            ("a", "2026-01-01 10:00", "cardA", "d1", "m1", 10),
            ("b", "2026-01-01 11:00", "cardA", "d1", "m1", 30),
        ],
    )
    build_features(conn)
    assert features_of(conn, "a")["amount_vs_card_avg_7d"] is None
    assert features_of(conn, "b")["amount_vs_card_avg_7d"] == pytest.approx(3.0)  # 30 / avg(10)


def test_build_features_twice_gives_same_table(conn):
    df = generate(GeneratorConfig(n_customers=50, n_merchants=40, days=14, seed=7))
    load_transactions(conn, df)
    build_staging(conn)
    build_features(conn)
    first = conn.execute(FEATURE_QUERY).fetchall()
    build_features(conn)
    assert conn.execute(FEATURE_QUERY).fetchall() == first
    assert len(first) == len(df)


def past_features(conn, cutoff):
    """All feature rows with timestamp up to the cutoff, in a fixed order."""
    sql = (
        "SELECT * FROM features.transaction_features "
        'WHERE "timestamp" <= %s ORDER BY transaction_id'
    )
    return conn.execute(sql, (cutoff,)).fetchall()


def change_future_rows(conn, cutoff, how):
    """Delete or scramble every staging row after the cutoff, then rebuild the features."""
    if how == "delete":
        conn.execute('DELETE FROM staging.transactions WHERE "timestamp" > %s', (cutoff,))
    else:
        conn.execute(
            "UPDATE staging.transactions SET amount = 99999, card_id = 'cardX' "
            'WHERE "timestamp" > %s',
            (cutoff,),
        )
    conn.commit()
    build_features(conn)


def assert_past_unchanged(conn, cutoff, how, min_rows):
    """Core of the leakage proof: past features are identical after the future changes."""
    before = past_features(conn, cutoff)
    assert len(before) >= min_rows  # the comparison must cover a meaningful number of rows
    change_future_rows(conn, cutoff, how)
    assert past_features(conn, cutoff) == before


@pytest.mark.parametrize("how", ["delete", "alter"])
def test_no_future_leakage_on_generated_data(conn, how):
    df = generate(GeneratorConfig(n_customers=50, n_merchants=40, days=14, seed=7))
    load_transactions(conn, df)
    build_staging(conn)
    build_features(conn)
    assert_past_unchanged(conn, df["timestamp"].iloc[len(df) // 2], how, min_rows=100)


@pytest.mark.parametrize("how", ["delete", "alter"])
@pytest.mark.parametrize("new_card_each_row", [False, True])
def test_no_future_leakage_on_dense_data(conn, how, new_card_each_row):
    """Rows 10 minutes apart, so every window type is hit around the cutoff.

    - few cards that repeat: exercises the card and device windows;
    - a new card on every row: the merchant distinct-card count grows with each row, so a
      leak in that subquery changes the numbers (with repeating cards it would saturate).
    The sparse generated data above can miss a leaky window; this test was checked by
    injecting leaks on purpose (see the learn note).
    """
    base = pd.Timestamp("2026-01-01 08:00")
    rows = [
        (
            f"t{i:02d}",
            base + pd.Timedelta(minutes=10 * i),
            f"card{i}" if new_card_each_row else f"card{i % 3}",
            f"d{i % 2}",
            "m1",
            10 + i,
        )
        for i in range(36)
    ]
    insert_staging(conn, rows)
    build_features(conn)
    assert_past_unchanged(conn, base + pd.Timedelta(minutes=10 * 18), how, min_rows=19)
