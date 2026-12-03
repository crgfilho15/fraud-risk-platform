-- Time-window features per card, device and merchant.
--
-- NO FUTURE LEAKAGE: every window ends at the current row and uses EXCLUDE GROUP.
-- EXCLUDE GROUP removes the current row AND any row with the same timestamp, so only
-- rows strictly earlier in time are counted. At scoring time we also only know the past.
--
-- RANGE BETWEEN INTERVAL '1 hour' PRECEDING AND CURRENT ROW means: all rows of the same
-- partition whose timestamp is within the last hour up to this row.
INSERT INTO features.transaction_features
WITH base AS (
    SELECT
        t.transaction_id,
        t."timestamp",
        t.is_fraud,
        t.amount,
        t.merchant_category,
        t.country,
        count(*) OVER card_1h                    AS card_cnt_1h,
        count(*) OVER card_24h                   AS card_cnt_24h,
        count(*) OVER card_7d                    AS card_cnt_7d,
        coalesce(sum(t.amount) OVER card_1h, 0)  AS card_sum_1h,
        coalesce(sum(t.amount) OVER card_24h, 0) AS card_sum_24h,
        coalesce(sum(t.amount) OVER card_7d, 0)  AS card_sum_7d,
        count(*) OVER device_1h                  AS device_cnt_1h,
        count(*) OVER device_24h                 AS device_cnt_24h,
        count(*) OVER device_7d                  AS device_cnt_7d,
        count(*) OVER merchant_24h               AS merchant_cnt_24h,
        count(*) OVER merchant_7d                AS merchant_cnt_7d,
        m.cards_24h                              AS merchant_cards_24h,
        m.cards_7d                               AS merchant_cards_7d
    FROM staging.transactions t
    -- count(DISTINCT ...) is not allowed in a window function, so distinct cards per
    -- merchant use a subquery. "< t.timestamp" is strictly earlier, same rule as above.
    CROSS JOIN LATERAL (
        SELECT
            count(DISTINCT s.card_id) FILTER (
                WHERE s."timestamp" >= t."timestamp" - INTERVAL '24 hours') AS cards_24h,
            count(DISTINCT s.card_id) AS cards_7d
        FROM staging.transactions s
        WHERE s.merchant_id = t.merchant_id
          AND s."timestamp" >= t."timestamp" - INTERVAL '7 days'
          AND s."timestamp" < t."timestamp"
    ) m
    WINDOW
        card_1h AS (PARTITION BY t.card_id ORDER BY t."timestamp"
            RANGE BETWEEN INTERVAL '1 hour' PRECEDING AND CURRENT ROW EXCLUDE GROUP),
        card_24h AS (PARTITION BY t.card_id ORDER BY t."timestamp"
            RANGE BETWEEN INTERVAL '24 hours' PRECEDING AND CURRENT ROW EXCLUDE GROUP),
        card_7d AS (PARTITION BY t.card_id ORDER BY t."timestamp"
            RANGE BETWEEN INTERVAL '7 days' PRECEDING AND CURRENT ROW EXCLUDE GROUP),
        device_1h AS (PARTITION BY t.device_id ORDER BY t."timestamp"
            RANGE BETWEEN INTERVAL '1 hour' PRECEDING AND CURRENT ROW EXCLUDE GROUP),
        device_24h AS (PARTITION BY t.device_id ORDER BY t."timestamp"
            RANGE BETWEEN INTERVAL '24 hours' PRECEDING AND CURRENT ROW EXCLUDE GROUP),
        device_7d AS (PARTITION BY t.device_id ORDER BY t."timestamp"
            RANGE BETWEEN INTERVAL '7 days' PRECEDING AND CURRENT ROW EXCLUDE GROUP),
        merchant_24h AS (PARTITION BY t.merchant_id ORDER BY t."timestamp"
            RANGE BETWEEN INTERVAL '24 hours' PRECEDING AND CURRENT ROW EXCLUDE GROUP),
        merchant_7d AS (PARTITION BY t.merchant_id ORDER BY t."timestamp"
            RANGE BETWEEN INTERVAL '7 days' PRECEDING AND CURRENT ROW EXCLUDE GROUP)
)
SELECT
    transaction_id, "timestamp", is_fraud, amount, merchant_category, country,
    card_cnt_1h, card_cnt_24h, card_cnt_7d,
    card_sum_1h, card_sum_24h, card_sum_7d,
    device_cnt_1h, device_cnt_24h, device_cnt_7d,
    merchant_cnt_24h, merchant_cnt_7d, merchant_cards_24h, merchant_cards_7d,
    -- how large is this amount compared with the card's average in the last 7 days
    amount::double precision / NULLIF(card_sum_7d::double precision / NULLIF(card_cnt_7d, 0), 0)
FROM base
