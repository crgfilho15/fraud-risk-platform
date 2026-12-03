-- Cleaned, typed copy of raw.transactions. Filled by fraudrisk.data.staging.build_staging(),
-- not by this file: a migration creates structure, it does not move data.
CREATE TABLE IF NOT EXISTS staging.transactions (
    transaction_id    TEXT PRIMARY KEY,
    "timestamp"       TIMESTAMP NOT NULL,
    customer_id       TEXT NOT NULL,
    card_id           TEXT NOT NULL,
    device_id         TEXT NOT NULL,
    merchant_id       TEXT NOT NULL,
    merchant_category TEXT NOT NULL,
    country           CHAR(2) NOT NULL,
    amount            NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    is_fraud          BOOLEAN NOT NULL,
    fraud_pattern     TEXT
);

CREATE INDEX IF NOT EXISTS idx_staging_transactions_card_ts
    ON staging.transactions (card_id, "timestamp");
CREATE INDEX IF NOT EXISTS idx_staging_transactions_device_ts
    ON staging.transactions (device_id, "timestamp");
CREATE INDEX IF NOT EXISTS idx_staging_transactions_merchant_ts
    ON staging.transactions (merchant_id, "timestamp");
