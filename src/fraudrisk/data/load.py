"""Load generated transactions into Postgres (raw layer), safely repeatable.

Idempotent: running twice leaves the same rows, because the insert uses
ON CONFLICT (transaction_id) DO NOTHING and migrations use IF NOT EXISTS.
"""

import logging
from pathlib import Path

import pandas as pd
import psycopg

from fraudrisk.config import load_db_config
from fraudrisk.data.generator import OUTPUT_COLUMNS, generate

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "sql" / "migrations"

INSERT_SQL = f"""
INSERT INTO raw.transactions ({", ".join(f'"{c}"' for c in OUTPUT_COLUMNS)})
VALUES ({", ".join(["%s"] * len(OUTPUT_COLUMNS))})
ON CONFLICT (transaction_id) DO NOTHING
"""


def apply_migrations(conn: psycopg.Connection, migrations_dir: Path = MIGRATIONS_DIR) -> None:
    """Run every numbered .sql file in order. Each file is safe to re-run."""
    for path in sorted(migrations_dir.glob("*.sql")):
        logger.info("applying migration %s", path.name)
        conn.execute(path.read_text(encoding="utf-8"))
    conn.commit()


def to_rows(df: pd.DataFrame) -> list[tuple]:
    """Turn the DataFrame into plain Python tuples; missing values become None (SQL NULL)."""
    clean = df[OUTPUT_COLUMNS].astype(object).where(df[OUTPUT_COLUMNS].notna(), None)
    return [tuple(row) for row in clean.itertuples(index=False, name=None)]


def load_transactions(conn: psycopg.Connection, df: pd.DataFrame) -> int:
    """Insert rows into raw.transactions; return how many were actually new."""
    with conn.cursor() as cur:
        cur.executemany(INSERT_SQL, to_rows(df))
        inserted = cur.rowcount
    conn.commit()
    logger.info("inserted %d new rows (of %d given)", inserted, len(df))
    return inserted


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = generate()
    with psycopg.connect(load_db_config().dsn) as conn:
        apply_migrations(conn)
        load_transactions(conn, df)


if __name__ == "__main__":
    main()
