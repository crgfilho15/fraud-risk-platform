-- Raw transactions, as the generator produced them.
-- transaction_id is the primary key: it is what makes re-loading idempotent
-- (INSERT ... ON CONFLICT (transaction_id) DO NOTHING skips rows already there).
CREATE TABLE IF NOT EXISTS raw.transactions (
    transaction_id    TEXT PRIMARY KEY,
    "timestamp"       TIMESTAMP NOT NULL,
    customer_id       TEXT NOT NULL,
    card_id           TEXT NOT NULL,
    device_id         TEXT NOT NULL,
    merchant_id       TEXT NOT NULL,
    merchant_category TEXT NOT NULL,
    country           TEXT NOT NULL,
    amount            NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    is_fraud          BOOLEAN NOT NULL,
    fraud_pattern     TEXT
);

-- Window-function features read rows per card ordered by time.
CREATE INDEX IF NOT EXISTS idx_raw_transactions_card_ts
    ON raw.transactions (card_id, "timestamp");
