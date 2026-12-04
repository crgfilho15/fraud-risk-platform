"""Configuration read from environment variables, in one place.

Values live in `.env` (never in git). Docker Compose reads `.env` by itself;
for Python scripts, export the variables or use a tool that loads `.env`.
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class DbConfig:
    user: str
    password: str
    dbname: str
    host: str = "localhost"
    port: int = 5432

    @property
    def dsn(self) -> str:
        """Connection string in the format psycopg accepts."""
        return (
            f"host={self.host} port={self.port} dbname={self.dbname} "
            f"user={self.user} password={self.password}"
        )


def load_db_config() -> DbConfig:
    """Build DbConfig from POSTGRES_* variables; fail early if one is missing."""
    missing = [
        k for k in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB") if k not in os.environ
    ]
    if missing:
        raise RuntimeError(f"Missing environment variables: {', '.join(missing)}")
    return DbConfig(
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname=os.environ["POSTGRES_DB"],
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
    )


def mlflow_tracking_uri() -> str:
    """Where MLflow keeps runs. Default: a local SQLite file (ignored by git).

    Set MLFLOW_TRACKING_URI to point to a server later (phase 2 onwards).
    """
    return os.environ.get("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db")


def model_name() -> str:
    """Name of the registered MLflow model the API serves (latest version is used)."""
    return os.environ.get("MODEL_NAME", "fraud-gradient-boosting")
