"""Database tests: need a running Postgres (POSTGRES_* variables set), else they are skipped."""

import os

import psycopg
import pytest

from fraudrisk.config import load_db_config
from fraudrisk.data.generator import GeneratorConfig, generate
from fraudrisk.data.load import apply_migrations, load_transactions, to_rows

REQUIRED = ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB")
needs_db = pytest.mark.skipif(
    not all(k in os.environ for k in REQUIRED), reason="POSTGRES_* variables not set"
)


@pytest.fixture(scope="module")
def small_df():
    return generate(GeneratorConfig(n_customers=50, n_merchants=40, days=14, seed=7))


@pytest.fixture
def conn():
    with psycopg.connect(load_db_config().dsn) as c:
        apply_migrations(c)
        c.execute("TRUNCATE raw.transactions")
        c.commit()
        yield c


def test_to_rows_turns_missing_into_none(small_df):
    rows = to_rows(small_df)
    assert len(rows) == len(small_df)
    assert any(r[-1] is None for r in rows)  # legit rows have no fraud_pattern


def test_load_config_fails_loudly_without_variables(monkeypatch):
    for k in REQUIRED:
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(RuntimeError, match="Missing environment variables"):
        load_db_config()


@needs_db
def test_load_inserts_all_rows(conn, small_df):
    assert load_transactions(conn, small_df) == len(small_df)
    count = conn.execute("SELECT count(*) FROM raw.transactions").fetchone()[0]
    assert count == len(small_df)


@needs_db
def test_load_twice_does_not_duplicate(conn, small_df):
    load_transactions(conn, small_df)
    second = load_transactions(conn, small_df)
    count = conn.execute("SELECT count(*) FROM raw.transactions").fetchone()[0]
    assert second == 0
    assert count == len(small_df)


@needs_db
def test_migrations_can_run_twice(conn):
    apply_migrations(conn)
    apply_migrations(conn)
