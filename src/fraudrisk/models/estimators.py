"""The three models we compare: a hand-written rule, logistic regression, gradient boosting.

Each learned model is a scikit-learn Pipeline (preprocessing + model in one object), so the
same steps run at training and at scoring time and nothing is forgotten.
"""

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, OrdinalEncoder, StandardScaler

from fraudrisk.models.dataset import CATEGORICAL_FEATURES, NUMERIC_FEATURES

SEED = 42


def rule_score(df: pd.DataFrame) -> np.ndarray:
    """Hand-written baseline: a score from 0 to 4, one point share per warning sign.

    Each sign is capped, so one extreme value cannot dominate:
    - many transactions on the card in the last hour (card testing)
    - many transactions on the device in the last hour (account takeover)
    - amount far above the card's 7-day average (unusual amount)
    - many different cards paying this merchant in 24 h (mule ring)
    NOTE: written by someone who knows how the generator makes fraud, so it is a
    stronger baseline than a rule written without that knowledge.
    """
    card = np.minimum(df["card_cnt_1h"], 5) / 5
    device = np.minimum(df["device_cnt_1h"], 5) / 5
    amount = np.minimum(df["amount_vs_card_avg_7d"].fillna(1.0), 10) / 10
    merchant = np.minimum(df["merchant_cards_24h"], 10) / 10
    return (card + device + amount + merchant).to_numpy()


def logistic_regression() -> Pipeline:
    """Baseline 2: scaled numbers and one-hot categories into a logistic regression.

    log1p tames the long tails of counts and sums; the median fills missing values (an extra
    column marks which were missing); StandardScaler puts all numbers on a similar scale,
    which logistic regression needs.
    """
    numeric = make_pipeline(
        FunctionTransformer(np.log1p, feature_names_out="one-to-one"),
        SimpleImputer(strategy="median", add_indicator=True),
        StandardScaler(),
    )
    pre = ColumnTransformer(
        [
            ("num", numeric, NUMERIC_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ]
    )
    model = LogisticRegression(class_weight="balanced", max_iter=1000, random_state=SEED)
    return Pipeline([("pre", pre), ("model", model)])


def gradient_boosting() -> Pipeline:
    """The candidate: histogram gradient boosting (trees built one after another).

    Trees do not need scaling and handle missing values themselves. Categories become integer
    codes and are declared categorical so the trees treat them as groups, not as an order.
    """
    pre = ColumnTransformer(
        [
            ("num", "passthrough", NUMERIC_FEATURES),
            (
                "cat",
                OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=np.nan),
                CATEGORICAL_FEATURES,
            ),
        ]
    )
    n_num = len(NUMERIC_FEATURES)
    cat_mask = [False] * n_num + [True] * len(CATEGORICAL_FEATURES)
    model = HistGradientBoostingClassifier(
        class_weight="balanced",
        categorical_features=cat_mask,
        early_stopping=False,  # no hidden internal split: validation is ours to control
        random_state=SEED,
    )
    return Pipeline([("pre", pre), ("model", model)])
