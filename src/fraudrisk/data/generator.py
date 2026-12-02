"""Seeded generator of synthetic card transactions.

Step 1: build a fixed "world" of customers and merchants.
Step 2: generate normal (legitimate) transactions.
Step 3: inject fraud incidents from `patterns.py` until the target fraud rate is reached.

The same `GeneratorConfig` (including the seed) always gives the same table.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from fraudrisk.data.patterns import COUNTRIES, PATTERNS, ROW_COLUMNS, World

logger = logging.getLogger(__name__)

CATEGORIES = ["grocery", "restaurant", "fuel", "online_retail", "travel", "electronics", "health"]
HOME_COUNTRIES = ["PT", "ES", "FR", "DE", "BR"]
HOME_PROBS = [0.70, 0.10, 0.08, 0.07, 0.05]
N_FAVORITES = 5

OUTPUT_COLUMNS = [
    "transaction_id",
    "timestamp",
    "customer_id",
    "card_id",
    "device_id",
    "merchant_id",
    "merchant_category",
    "country",
    "amount",
    "is_fraud",
    "fraud_pattern",
]


@dataclass(frozen=True)
class GeneratorConfig:
    """All settings of the generator. Change the seed to get different data."""

    seed: int = 42
    n_customers: int = 2000
    n_merchants: int = 300
    days: int = 90
    start: pd.Timestamp = field(default_factory=lambda: pd.Timestamp("2026-01-01"))
    tx_per_customer_per_day: float = 0.4
    fraud_rate: float = 0.015

    def validate(self) -> None:
        if self.days < 14:
            raise ValueError("days must be at least 14 (mule rings last 7 days)")
        if self.n_customers < 20 or self.n_merchants < N_FAVORITES:
            raise ValueError("n_customers must be >= 20 and n_merchants >= 5")
        if not 0 < self.fraud_rate < 0.2:
            raise ValueError("fraud_rate must be between 0 and 0.2")
        if self.tx_per_customer_per_day <= 0:
            raise ValueError("tx_per_customer_per_day must be positive")


def build_world(rng: np.random.Generator, cfg: GeneratorConfig) -> World:
    """Create customers (one card, two devices, a home country, a typical amount)."""
    n = cfg.n_customers
    ids = np.arange(n)
    return World(
        start=cfg.start,
        total_seconds=cfg.days * 86400,
        customer_ids=np.array([f"cus_{i:05d}" for i in ids]),
        card_ids=np.array([f"crd_{i:05d}" for i in ids]),
        home_country=rng.choice(HOME_COUNTRIES, p=HOME_PROBS, size=n),
        # Median typical amount is 35; some customers spend much more (log-normal).
        typical_amount=np.round(rng.lognormal(mean=np.log(35.0), sigma=0.5, size=n), 2),
        device_primary=np.array([f"dev_{i:05d}_a" for i in ids]),
        device_secondary=np.array([f"dev_{i:05d}_b" for i in ids]),
        favorite_merchants=rng.integers(0, cfg.n_merchants, size=(n, N_FAVORITES)),
        merchant_ids=np.array([f"mer_{j:04d}" for j in range(cfg.n_merchants)]),
    )


def generate_legitimate(
    rng: np.random.Generator, world: World, cfg: GeneratorConfig
) -> pd.DataFrame:
    """Normal behavior: each customer buys mostly at favorite merchants with typical amounts."""
    n = world.n_customers
    counts = rng.poisson(cfg.tx_per_customer_per_day * cfg.days, size=n)
    cust = np.repeat(np.arange(n), counts)
    m = len(cust)

    seconds = rng.integers(0, world.total_seconds, size=m)
    favorite = world.favorite_merchants[cust, rng.integers(0, N_FAVORITES, size=m)]
    anywhere = rng.integers(0, len(world.merchant_ids), size=m)
    merchant_idx = np.where(rng.random(m) < 0.80, favorite, anywhere)

    amounts = rng.lognormal(mean=np.log(world.typical_amount[cust]), sigma=0.6)
    devices = np.where(
        rng.random(m) < 0.85, world.device_primary[cust], world.device_secondary[cust]
    )
    countries = np.where(rng.random(m) < 0.97, world.home_country[cust], rng.choice(COUNTRIES, m))

    return pd.DataFrame(
        {
            "timestamp": world.start + pd.to_timedelta(seconds, unit="s"),
            "customer_id": world.customer_ids[cust],
            "card_id": world.card_ids[cust],
            "device_id": devices,
            "merchant_id": world.merchant_ids[merchant_idx],
            "country": countries,
            "amount": np.round(np.maximum(amounts, 0.5), 2),
            "is_fraud": False,
            "fraud_pattern": None,
        }
    )[ROW_COLUMNS]


def inject_fraud(
    rng: np.random.Generator, world: World, cfg: GeneratorConfig, n_legit: int
) -> pd.DataFrame:
    """Create incidents of each pattern until its share of the fraud target is reached."""
    target = cfg.fraud_rate * n_legit
    parts: list[pd.DataFrame] = []
    incident_no = 0
    for name, (pattern_fn, share) in PATTERNS.items():
        budget, emitted = target * share, 0
        while emitted < budget:
            rows = pattern_fn(rng, world, incident_no)
            parts.append(rows)
            emitted += len(rows)
            incident_no += 1
        logger.info("pattern %s: %d fraud transactions", name, emitted)
    return pd.concat(parts, ignore_index=True)


def generate(cfg: GeneratorConfig | None = None) -> pd.DataFrame:
    """Generate the full transaction table, sorted by time, with a unique transaction_id."""
    cfg = cfg or GeneratorConfig()
    cfg.validate()
    logger.info("generating data with seed=%d", cfg.seed)
    rng = np.random.default_rng(cfg.seed)

    world = build_world(rng, cfg)
    legit = generate_legitimate(rng, world, cfg)
    fraud = inject_fraud(rng, world, cfg, n_legit=len(legit))

    df = pd.concat([legit, fraud], ignore_index=True)
    df = df.sort_values("timestamp", kind="stable").reset_index(drop=True)
    df.insert(0, "transaction_id", [f"txn_{i:08d}" for i in range(len(df))])

    categories = rng.choice(CATEGORIES, size=len(world.merchant_ids))
    category_of = dict(zip(world.merchant_ids, categories, strict=True))
    df["merchant_category"] = df["merchant_id"].map(category_of)

    logger.info("generated %d transactions, fraud rate %.3f", len(df), df["is_fraud"].mean())
    return df[OUTPUT_COLUMNS]
