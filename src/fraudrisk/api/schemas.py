"""The contract of the API: what /score accepts and what it returns.

Pydantic checks every request BEFORE our code runs. A bad request (negative count, unknown
country, missing field) gets HTTP 422 with a clear message, and never reaches the model.

The request holds the FEATURES of one transaction, already computed (window counts per card,
device and merchant). In production these would come from a feature store or from the same SQL
used in training; see docs/DECISIONS.md. A test checks that this schema and the model's
FEATURES list never drift apart.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from fraudrisk.data.generator import CATEGORIES
from fraudrisk.data.patterns import COUNTRIES

# Literal types are built from the generator lists: one source of truth for allowed values.
MerchantCategory = Literal[tuple(CATEGORIES)]  # type: ignore[valid-type]
Country = Literal[tuple(COUNTRIES)]  # type: ignore[valid-type]

Count = Field(ge=0, le=100_000)
Money = Field(ge=0, le=10_000_000)


class TransactionFeatures(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a misspelled field is an error, not ignored

    amount: float = Field(gt=0, le=10_000_000)
    card_cnt_1h: int = Count
    card_cnt_24h: int = Count
    card_cnt_7d: int = Count
    card_sum_1h: float = Money
    card_sum_24h: float = Money
    card_sum_7d: float = Money
    device_cnt_1h: int = Count
    device_cnt_24h: int = Count
    device_cnt_7d: int = Count
    merchant_cnt_24h: int = Count
    merchant_cnt_7d: int = Count
    merchant_cards_24h: int = Count
    merchant_cards_7d: int = Count
    # null on the first transaction of a card: there is no history to compare with.
    amount_vs_card_avg_7d: float | None = Field(default=None, ge=0, le=1_000_000)
    merchant_category: MerchantCategory
    country: Country


class Reason(BaseModel):
    feature: str
    value: float | str | None
    contribution: float = Field(description="SHAP contribution in log-odds; positive = more risk")


class ScoreResponse(BaseModel):
    probability: float = Field(ge=0, le=1, description="calibrated probability of fraud")
    flagged: bool = Field(description="probability >= decision threshold chosen on validation")
    threshold: float
    reasons: list[Reason] = Field(description="up to 3 features that raised the risk the most")
    model_version: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
    model_name: str
    model_version: str
