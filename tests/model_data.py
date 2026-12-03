"""A small made-up feature table shared by the model tests (no database needed)."""

import numpy as np
import pandas as pd

from fraudrisk.models.dataset import LABEL, NUMERIC_FEATURES


def make_df(n=3000, seed=0):
    """Rows spread over Jan to Mar. Fraud is clearly tied to card_cnt_1h and amount ratio."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({c: rng.poisson(1.0, n).astype(float) for c in NUMERIC_FEATURES})
    df["amount_vs_card_avg_7d"] = rng.uniform(0.5, 2.0, n)
    fraud = rng.random(n) < 0.06
    df.loc[fraud, "card_cnt_1h"] += 4
    df.loc[fraud, "amount_vs_card_avg_7d"] *= 4
    df["merchant_category"] = rng.choice(["grocery", "fuel", "travel"], n)
    df["country"] = rng.choice(["PT", "ES", "FR"], n)
    df[LABEL] = fraud
    df["timestamp"] = pd.date_range("2026-01-01", "2026-03-31", periods=n)
    df.loc[rng.random(n) < 0.1, "amount_vs_card_avg_7d"] = np.nan  # missing values happen
    return df
