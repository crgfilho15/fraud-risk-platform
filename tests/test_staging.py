"""Staging and data-quality tests. Need a running Postgres (POSTGRES_* set), else skipped."""

import os

import psycopg
import pytest

from fraudrisk.config import load_db_config
from fraudrisk.data.generator import GeneratorConfig, generate
from fraudrisk.data.load import apply_migrations, load_transactions
from fraudrisk.data.staging import DataQualityError, build_staging, check_quality

REQUIRED = ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB")
pytestmark = pytest.mark.skipif(
    not all(k in os.environ for k in REQUIRED), reason="POSTGRES_* variables not set"
)


@pytest.fixture(scope="module")
def small_df():
    return generate(GeneratorConfig(n_customers=50, n_merchants=40, days=14, seed=7))


@pytest.fixture
def conn(small_df):
    with psycopg.connect(load_db_config().dsn) as c:
        apply_migrations(c)
        c.execute("TRUNCATE raw.transactions, staging.transactions")
        c.commit()
        load_transactions(c, small_df)
        yield c


def test_build_staging_copies_all_rows(conn, small_df):
    assert build_staging(conn) == len(small_df)


def test_build_staging_twice_does_not_duplicate(conn, small_df):
    build_staging(conn)
    assert build_staging(conn) == 0
    count = conn.execute("SELECT count(*) FROM staging.transactions").fetchone()[0]
    assert count == len(small_df)


def test_clean_data_passes_quality_checks(conn):
    build_staging(conn)
    check_quality(conn)


def test_empty_staging_fails_loudly(conn):
    with pytest.raises(DataQualityError, match="empty"):
        check_quality(conn)


def test_bad_rows_fail_and_all_problems_are_reported(conn):
    build_staging(conn)
    conn.execute(
        "UPDATE staging.transactions SET country = 'x' WHERE transaction_id = 'txn_00000000'"
    )
    conn.execute(
        "UPDATE staging.transactions SET is_fraud = true, fraud_pattern = NULL "
        "WHERE transaction_id = 'txn_00000001'"
    )
    conn.commit()
    with pytest.raises(DataQualityError) as err:
        check_quality(conn)
    assert "bad country code: 1 rows" in str(err.value)
    assert "fraud without pattern" in str(err.value)
