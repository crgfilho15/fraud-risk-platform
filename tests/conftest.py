"""Shared test setup.

DB tests TRUNCATE tables, so they must never touch the development database. This fixture
creates a separate database named "<POSTGRES_DB>_test" and points POSTGRES_DB at it for the
whole test session. The development data is left alone.
"""

import os

import psycopg
import pytest
from psycopg import sql

from fraudrisk.config import load_db_config

REQUIRED = ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB")


@pytest.fixture(scope="session", autouse=True)
def isolated_test_database():
    if not all(k in os.environ for k in REQUIRED):
        yield  # DB tests are skipped by their own marker
        return
    cfg = load_db_config()
    test_db = f"{cfg.dbname}_test"
    # CREATE DATABASE cannot run inside a transaction, so autocommit is needed here.
    with psycopg.connect(cfg.dsn, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (test_db,))
        if exists.fetchone() is None:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(test_db)))
    original = os.environ["POSTGRES_DB"]
    os.environ["POSTGRES_DB"] = test_db
    yield
    os.environ["POSTGRES_DB"] = original
