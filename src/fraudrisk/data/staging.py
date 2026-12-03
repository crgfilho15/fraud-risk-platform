"""Build the staging layer from raw and check data quality.

Staging is a cleaned, typed copy of raw. Quality checks fail loudly: bad data must
stop the pipeline, not reach the model.
"""

import logging

import psycopg

logger = logging.getLogger(__name__)

BUILD_SQL = """
INSERT INTO staging.transactions
    (transaction_id, "timestamp", customer_id, card_id, device_id, merchant_id,
     merchant_category, country, amount, is_fraud, fraud_pattern)
SELECT transaction_id, "timestamp", btrim(customer_id), btrim(card_id), btrim(device_id),
       btrim(merchant_id), btrim(merchant_category), upper(btrim(country)), amount,
       is_fraud, fraud_pattern
FROM raw.transactions
ON CONFLICT (transaction_id) DO NOTHING
"""

# Each check is a name and a query that counts BAD rows. Zero means the check passed.
CHECKS = {
    "empty ids": """
        SELECT count(*) FROM staging.transactions
        WHERE transaction_id = '' OR card_id = '' OR device_id = '' OR merchant_id = ''
    """,
    "bad country code": """
        SELECT count(*) FROM staging.transactions WHERE country !~ '^[A-Z]{2}$'
    """,
    "amount out of range": """
        SELECT count(*) FROM staging.transactions WHERE amount <= 0 OR amount > 100000
    """,
    "fraud without pattern": """
        SELECT count(*) FROM staging.transactions WHERE is_fraud AND fraud_pattern IS NULL
    """,
    "pattern without fraud": """
        SELECT count(*) FROM staging.transactions WHERE NOT is_fraud AND fraud_pattern IS NOT NULL
    """,
    "timestamp in the future": """
        SELECT count(*) FROM staging.transactions WHERE "timestamp" > now() + interval '1 day'
    """,
}


class DataQualityError(Exception):
    """Raised when at least one data-quality check finds bad rows."""


def build_staging(conn: psycopg.Connection) -> int:
    """Copy new rows from raw to staging (idempotent); return how many were new."""
    with conn.cursor() as cur:
        cur.execute(BUILD_SQL)
        inserted = cur.rowcount
    conn.commit()
    logger.info("staging: %d new rows", inserted)
    return inserted


def check_quality(conn: psycopg.Connection) -> None:
    """Run every check; raise DataQualityError listing all failures (not just the first)."""
    failures = []
    for name, sql in CHECKS.items():
        bad = conn.execute(sql).fetchone()[0]
        if bad:
            failures.append(f"{name}: {bad} rows")
    # A table that is silently empty is also a failure.
    total = conn.execute("SELECT count(*) FROM staging.transactions").fetchone()[0]
    if total == 0:
        failures.append("staging.transactions is empty")
    if failures:
        raise DataQualityError("; ".join(failures))
    logger.info("data quality: %d checks passed on %d rows", len(CHECKS) + 1, total)
