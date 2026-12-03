"""Build the features layer from staging by running one SQL file."""

import logging
from pathlib import Path

import psycopg

logger = logging.getLogger(__name__)

BUILD_SQL_PATH = (
    Path(__file__).resolve().parents[3] / "sql" / "features" / "build_transaction_features.sql"
)


def build_features(conn: psycopg.Connection) -> int:
    """Rebuild features.transaction_features from staging; return the number of rows.

    Full rebuild (TRUNCATE + INSERT in one transaction): simple and always consistent.
    Running it twice gives the same table, so it is idempotent.
    """
    with conn.cursor() as cur:
        cur.execute("TRUNCATE features.transaction_features")
        cur.execute(BUILD_SQL_PATH.read_text(encoding="utf-8"))
        rows = cur.rowcount
    conn.commit()  # TRUNCATE and INSERT become visible together, or not at all
    logger.info("features: %d rows", rows)
    return rows
