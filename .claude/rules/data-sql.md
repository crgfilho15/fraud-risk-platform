---
paths:
  - "sql/**"
  - "src/fraudrisk/data/**"
  - "src/fraudrisk/features/**"
---
# Data and SQL rules
- Synthetic generator is seeded and deterministic; the same seed gives the same data. Fraud patterns (card testing bursts, account takeover, mule rings, unusual geography or amount) are written explicitly and documented, so the owner can explain what the model is learning.
- Layers in Postgres: `raw` (as generated), `staging` (typed, cleaned), `features` (model inputs). Schema changes go in numbered files in `sql/migrations/`.
- Features use window functions over time (counts and sums over the last 1 h, 24 h, 7 d per card, device, merchant). Every feature must be computable at scoring time using only past rows; add a test that proves no future leakage.
- Ingestion is idempotent: re-running must not duplicate rows.
- Add data-quality checks (nulls, duplicates, ranges) that fail loudly.
