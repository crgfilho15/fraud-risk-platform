"""Read model data from the features layer and split it by time into train, validation, test.

A random split would put future transactions in the training set. Here the split is by date:
train < validation < test, never shuffled. That is how the model is used in real life:
trained on the past, scoring the future.

- train: fit the models.
- validation: choose the model and the decision threshold.
- test: look at ONCE, at the end, to report an honest number. Never tune on it.
"""

import pandas as pd
import psycopg

LABEL = "is_fraud"

# Explicit list of model inputs (a whitelist). A new column in the table does NOT become a
# feature by accident. Not in the list on purpose: transaction_id (an identifier),
# timestamp (would let the model memorise dates) and is_fraud (the answer).
NUMERIC_FEATURES = [
    "amount",
    "card_cnt_1h",
    "card_cnt_24h",
    "card_cnt_7d",
    "card_sum_1h",
    "card_sum_24h",
    "card_sum_7d",
    "device_cnt_1h",
    "device_cnt_24h",
    "device_cnt_7d",
    "merchant_cnt_24h",
    "merchant_cnt_7d",
    "merchant_cards_24h",
    "merchant_cards_7d",
    "amount_vs_card_avg_7d",
]
CATEGORICAL_FEATURES = ["merchant_category", "country"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

# Train: 1 Jan to 19 Feb (50 days). Validation: 20 Feb to 11 Mar (20 days).
# Test: 12 Mar to 31 Mar (20 days).
VALID_START = pd.Timestamp("2026-02-20")
TEST_START = pd.Timestamp("2026-03-12")


def load_features(conn: psycopg.Connection) -> pd.DataFrame:
    """Read features.transaction_features into a DataFrame, ordered by time."""
    cur = conn.execute(
        'SELECT * FROM features.transaction_features ORDER BY "timestamp", transaction_id'
    )
    columns = [d.name for d in cur.description]
    df = pd.DataFrame(cur.fetchall(), columns=columns)
    # NUMERIC columns arrive as Decimal objects; models need floats.
    for col in NUMERIC_FEATURES:
        df[col] = df[col].astype("float64")
    return df


def temporal_split(
    df: pd.DataFrame,
    valid_start: pd.Timestamp = VALID_START,
    test_start: pd.Timestamp = TEST_START,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (train, validation, test) by date. Each part must contain both classes."""
    if not valid_start < test_start:
        raise ValueError("valid_start must be earlier than test_start")
    parts = {
        "train": df[df["timestamp"] < valid_start],
        "validation": df[(df["timestamp"] >= valid_start) & (df["timestamp"] < test_start)],
        "test": df[df["timestamp"] >= test_start],
    }
    for name, part in parts.items():
        if part.empty:
            raise ValueError(f"{name} set is empty")
        if part[LABEL].nunique() < 2:
            raise ValueError(f"{name} set has only one class; cannot train or evaluate")
    return parts["train"], parts["validation"], parts["test"]
