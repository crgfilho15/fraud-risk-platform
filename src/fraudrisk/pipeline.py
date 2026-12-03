"""Run the whole data pipeline in order: generate, load raw, build staging, check, features.

Usage: python -m fraudrisk.pipeline
Every step is idempotent, so running this twice gives the same final tables.
"""

import logging
import time

import psycopg

from fraudrisk.config import load_db_config
from fraudrisk.data.generator import generate
from fraudrisk.data.load import apply_migrations, load_transactions
from fraudrisk.data.staging import build_staging, check_quality
from fraudrisk.features.build import build_features

logger = logging.getLogger(__name__)


def run() -> None:
    df = generate()
    with psycopg.connect(load_db_config().dsn) as conn:
        apply_migrations(conn)
        steps = [
            ("load raw", lambda: load_transactions(conn, df)),
            ("build staging", lambda: build_staging(conn)),
            ("check quality", lambda: check_quality(conn)),
            ("build features", lambda: build_features(conn)),
        ]
        for name, step in steps:
            start = time.perf_counter()
            step()
            logger.info("%s done in %.1fs", name, time.perf_counter() - start)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run()
