"""Fraud patterns written by hand.

Each pattern is one small function. It creates one "incident" (one fraud story) and
returns the fraudulent transactions of that incident. The model will later learn these
stories, so they are explicit and documented in docs/FRAUD_PATTERNS.md.

All randomness comes from the `rng` argument, so the same seed gives the same data.
These patterns are invented by us: scores on this data do not transfer to real fraud.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

COUNTRIES = ["PT", "ES", "FR", "DE", "GB", "US", "BR", "IN", "TR"]

# Columns that every pattern returns. The generator adds transaction_id and category.
ROW_COLUMNS = [
    "timestamp",
    "customer_id",
    "card_id",
    "device_id",
    "merchant_id",
    "country",
    "amount",
    "is_fraud",
    "fraud_pattern",
]


@dataclass(frozen=True)
class World:
    """The fixed "universe" of customers and merchants that transactions come from."""

    start: pd.Timestamp
    total_seconds: int
    customer_ids: np.ndarray
    card_ids: np.ndarray
    home_country: np.ndarray
    typical_amount: np.ndarray
    device_primary: np.ndarray
    device_secondary: np.ndarray
    favorite_merchants: np.ndarray  # shape (n_customers, n_favorites), merchant indexes
    merchant_ids: np.ndarray

    @property
    def n_customers(self) -> int:
        return len(self.customer_ids)


def _foreign_country(rng: np.random.Generator, home: str) -> str:
    """A country different from the customer's home country."""
    others = [c for c in COUNTRIES if c != home]
    return str(rng.choice(others))


def _rows(
    world: World,
    seconds: np.ndarray,
    customer_idx: np.ndarray,
    merchant_idx: np.ndarray,
    amounts: np.ndarray,
    devices: np.ndarray,
    countries: np.ndarray,
    pattern: str,
) -> pd.DataFrame:
    """Build the transaction rows of one incident."""
    return pd.DataFrame(
        {
            "timestamp": world.start + pd.to_timedelta(seconds, unit="s"),
            "customer_id": world.customer_ids[customer_idx],
            "card_id": world.card_ids[customer_idx],
            "device_id": devices,
            "merchant_id": world.merchant_ids[merchant_idx],
            "country": countries,
            "amount": np.round(amounts, 2),
            "is_fraud": True,
            "fraud_pattern": pattern,
        }
    )[ROW_COLUMNS]


def card_testing(rng: np.random.Generator, world: World, incident_no: int) -> pd.DataFrame:
    """Card testing: a burst of 5 to 15 tiny purchases on one card within 10 minutes.

    A thief with a stolen card number checks if it works with small amounts, from a new
    device and a foreign country, at many different merchants.
    """
    victim = int(rng.integers(world.n_customers))
    n = int(rng.integers(5, 16))
    begin = int(rng.integers(0, world.total_seconds - 600))
    seconds = begin + np.sort(rng.integers(0, 600, size=n))
    country = _foreign_country(rng, str(world.home_country[victim]))
    return _rows(
        world,
        seconds,
        customer_idx=np.full(n, victim),
        merchant_idx=rng.integers(0, len(world.merchant_ids), size=n),
        amounts=rng.uniform(0.5, 5.0, size=n),
        devices=np.full(n, f"dev_fraud_{incident_no:05d}"),
        countries=np.full(n, country),
        pattern="card_testing",
    )


def account_takeover(rng: np.random.Generator, world: World, incident_no: int) -> pd.DataFrame:
    """Account takeover: 2 to 4 large purchases within 1 hour from a new device and country.

    The amounts are 4 to 12 times the customer's typical amount.
    """
    victim = int(rng.integers(world.n_customers))
    n = int(rng.integers(2, 5))
    begin = int(rng.integers(0, world.total_seconds - 3600))
    seconds = begin + np.sort(rng.integers(0, 3600, size=n))
    typical = float(world.typical_amount[victim])
    country = _foreign_country(rng, str(world.home_country[victim]))
    return _rows(
        world,
        seconds,
        customer_idx=np.full(n, victim),
        merchant_idx=rng.integers(0, len(world.merchant_ids), size=n),
        amounts=typical * rng.uniform(4.0, 12.0, size=n),
        devices=np.full(n, f"dev_fraud_{incident_no:05d}"),
        countries=np.full(n, country),
        pattern="account_takeover",
    )


def mule_ring(rng: np.random.Generator, world: World, incident_no: int) -> pd.DataFrame:
    """Mule ring: 5 to 8 cards pay the same 1 or 2 merchants, 3 to 8 times each, in 7 days.

    Each single card looks normal: its own device, its home country, medium amounts.
    The signal is on the merchant side: many different cards sending money to the same few
    merchants. This is why merchant-level features are needed.
    """
    ring_size = int(rng.integers(5, 9))
    cards = rng.choice(world.n_customers, size=ring_size, replace=False)
    mules = rng.choice(len(world.merchant_ids), size=int(rng.integers(1, 3)), replace=False)
    week = 7 * 86400
    begin = int(rng.integers(0, world.total_seconds - week))

    parts = []
    for card in cards:
        n = int(rng.integers(3, 9))
        parts.append(
            _rows(
                world,
                begin + np.sort(rng.integers(0, week, size=n)),
                customer_idx=np.full(n, card),
                merchant_idx=rng.choice(mules, size=n),
                amounts=rng.uniform(150.0, 900.0, size=n),
                devices=np.full(n, world.device_primary[card]),
                countries=np.full(n, world.home_country[card]),
                pattern="mule_ring",
            )
        )
    return pd.concat(parts, ignore_index=True)


def unusual_geo_amount(rng: np.random.Generator, world: World, incident_no: int) -> pd.DataFrame:
    """Unusual place and amount: one purchase abroad, 10 to 25 times the typical amount.

    It uses the customer's own device, so only the country and the amount look strange.
    """
    victim = int(rng.integers(world.n_customers))
    seconds = np.array([int(rng.integers(0, world.total_seconds))])
    return _rows(
        world,
        seconds,
        customer_idx=np.array([victim]),
        merchant_idx=rng.integers(0, len(world.merchant_ids), size=1),
        amounts=float(world.typical_amount[victim]) * rng.uniform(10.0, 25.0, size=1),
        devices=np.array([world.device_primary[victim]]),
        countries=np.array([_foreign_country(rng, str(world.home_country[victim]))]),
        pattern="unusual_geo_amount",
    )


PatternFn = Callable[[np.random.Generator, World, int], pd.DataFrame]

# name -> (function, share of the fraud transactions). The shares sum to 1.
PATTERNS: dict[str, tuple[PatternFn, float]] = {
    "card_testing": (card_testing, 0.35),
    "account_takeover": (account_takeover, 0.30),
    "mule_ring": (mule_ring, 0.20),
    "unusual_geo_amount": (unusual_geo_amount, 0.15),
}
