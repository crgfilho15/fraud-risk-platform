-- Model inputs, one row per transaction. Filled by fraudrisk.features.build.build_features()
-- from sql/features/build_transaction_features.sql.
-- is_fraud is the LABEL (what we predict), kept here only for training. It is not a feature.
-- fraud_pattern is deliberately NOT copied here: it would leak the answer.
CREATE TABLE IF NOT EXISTS features.transaction_features (
    transaction_id      TEXT PRIMARY KEY,
    "timestamp"         TIMESTAMP NOT NULL,
    is_fraud            BOOLEAN NOT NULL,
    amount              NUMERIC(12, 2) NOT NULL,
    merchant_category   TEXT NOT NULL,
    country             CHAR(2) NOT NULL,
    card_cnt_1h         INTEGER NOT NULL,
    card_cnt_24h        INTEGER NOT NULL,
    card_cnt_7d         INTEGER NOT NULL,
    card_sum_1h         NUMERIC(14, 2) NOT NULL,
    card_sum_24h        NUMERIC(14, 2) NOT NULL,
    card_sum_7d         NUMERIC(14, 2) NOT NULL,
    device_cnt_1h       INTEGER NOT NULL,
    device_cnt_24h      INTEGER NOT NULL,
    device_cnt_7d       INTEGER NOT NULL,
    merchant_cnt_24h    INTEGER NOT NULL,
    merchant_cnt_7d     INTEGER NOT NULL,
    merchant_cards_24h  INTEGER NOT NULL,
    merchant_cards_7d   INTEGER NOT NULL,
    amount_vs_card_avg_7d DOUBLE PRECISION  -- NULL when the card has no past 7d history
);
