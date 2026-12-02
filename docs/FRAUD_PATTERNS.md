# Fraud patterns in the synthetic data

The generator (`src/fraudrisk/data/generator.py`) creates normal transactions and then injects fraud "incidents" from `src/fraudrisk/data/patterns.py`. The same seed always gives the same data.

**Limit:** we wrote these patterns ourselves, so a model that finds them has only learned our own rules. Scores on this data do not say how a model would do on real fraud, where patterns are messier and change over time.

## Normal behavior (legitimate transactions)

- Each customer has one card, two devices (the main one is used 85% of the time) and a home country.
- Each customer has a typical amount (log-normal, median 35) and 5 favorite merchants (80% of purchases).
- 97% of purchases happen in the home country.
- Timestamps are uniform over the period. Real data has daily and weekly cycles; we do not model them yet.

## The four patterns

| Pattern | Share of fraud rows | Story | Signature the model can learn |
|---|---|---|---|
| `card_testing` | 35% | A thief tests a stolen card with tiny purchases. | 5 to 15 transactions in under 10 minutes, amounts of 0.50 to 5.00, new device, foreign country, many merchants |
| `account_takeover` | 30% | A thief controls the account and spends a lot fast. | 2 to 4 transactions in under 1 hour, amounts 4 to 12 times the customer's typical amount, new device, foreign country |
| `mule_ring` | 20% | A group of cards sends money to the same few merchants (money mules). | 5 to 8 cards, 1 or 2 shared merchants, 3 to 8 payments each over 7 days, amounts 150 to 900. Each card alone looks normal (own device, home country), so the signal is at merchant level |
| `unusual_geo_amount` | 15% | One strange purchase. | 1 transaction abroad, amount 10 to 25 times the typical amount, own device |

Overall fraud rate: about 1.5% (`fraud_rate=0.015`).

## Columns

`transaction_id`, `timestamp`, `customer_id`, `card_id`, `device_id`, `merchant_id`, `merchant_category`, `country`, `amount`, `is_fraud` (the label), `fraud_pattern` (which story, `None` for normal rows).

`fraud_pattern` is for analysis only. It must never be a model feature, because it would leak the label.

## Run

```
python -c "from fraudrisk.data.generator import generate; print(generate().head())"
```
