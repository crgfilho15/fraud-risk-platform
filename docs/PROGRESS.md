# Progress

Last session: 2026-12-03
Current phase: 1 (phase 0 closed 2026-12-02 by `/phase-gate`; reviewer found no blocking issues)

## CV and LinkedIn line unlocked
Phase 0 unlocks no CV line: a scaffold alone is not a result. Do not claim anything yet. The first honest line comes after phase 1: "Built a fraud-detection pipeline with SQL features, temporal validation and MLflow tracking (synthetic data)."

## Done
- Validated the starter-kit scaffold: package installs, `pytest` (1 test), `ruff check` and `ruff format --check` pass locally (Python 3.14.1, pytest 9.2.0, ruff 0.17.6).
- CI updated: `actions/checkout@v7`, `actions/setup-python@v7` (checked with `gh api`), pip cache, and `ruff format --check`.
- Dev dependencies got lower bounds (`pytest>=9.0`, `ruff>=0.17`).
- README rewritten: goal, synthetic-data limit, status, how to run.
- Decisions recorded in `docs/DECISIONS.md` (5 entries).
- Learn note `docs/learn/01-repo-packaging-ci.md` (7 questions); its 3 best questions were added to `docs/INTERVIEW_BANK.md`.

## What runs now
```
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m pytest
ruff check .
ruff format --check .
```

- Public repo: https://github.com/crgfilho15/fraud-risk-platform (pushed by the owner). CI green on the last pushed commit (run 46914879250). `START_HERE.md` removed.
- Tests: 20 pass with the database up (17 plus 3 skipped without it).

## Phase 1, block 1 (2026-12-02): synthetic data generator, done
- `src/fraudrisk/data/generator.py` and `patterns.py`: seeded generator, 4 fraud patterns (card testing, account takeover, mule ring, unusual geo/amount). Default run: 72,919 rows, 1.53% fraud.
- 15 tests in `tests/test_generator.py` (repeatability, fraud rate, each pattern's signature, invalid config).
- `docs/FRAUD_PATTERNS.md`, learn note `docs/learn/02-synthetic-data-generator.md`.
- Incident: the first push of this block failed CI because `.gitignore` rule `data/` hid `src/fraudrisk/data/`. Fixed with `/data/` (commit 71b167e, CI green, run 46914879250). Lesson: check `git ls-files` after each commit.
- Minimum Python raised to 3.12 (numpy 2.5 needs it); CI follows. See DECISIONS.
- Run: `python -c "from fraudrisk.data.generator import generate; print(generate().head())"`

## Phase 1, block 2 (2026-12-03): Postgres and ingestion, done locally
- `docker-compose.yml` (`postgres:18`, healthcheck), `sql/migrations/001_schemas.sql` and `002_raw_transactions.sql`.
- `src/fraudrisk/config.py` (env vars in one place) and `src/fraudrisk/data/load.py` (`apply_migrations`, idempotent `load_transactions`).
- `tests/test_load.py`: 5 tests. With the database up: 20 tests pass, 0 skipped. Without it: 17 pass, 3 skipped.
- CI got a `services: postgres` block. Confirmed green on GitHub (run 47089637379, 20 passed, 0 skipped, so the DB tests ran in CI).
- Decisions in DECISIONS (Postgres 18 and psycopg 3, loader applies migrations, `.env.*` deny rule narrowed). Learn note `docs/learn/03-postgres-ingestion.md`; 3 questions in INTERVIEW_BANK.
- The full-dataset run of the loader was done in block 3 (72,919 rows in `raw`).
- Run (bash): `docker compose up -d postgres`, then `set -a; . ./.env; set +a; python -m pytest`.

## Phase 1, block 3 (2026-12-03): SQL features and no-leakage test, done locally
- Staging: `sql/migrations/003_staging.sql`, `src/fraudrisk/data/staging.py` (`build_staging`, `check_quality` with 7 checks that raise `DataQualityError`).
- Features: `sql/migrations/004_features.sql`, `sql/features/build_transaction_features.sql` (window functions per card, device, merchant over 1 h, 24 h, 7 d; distinct cards per merchant via `LATERAL`), `src/fraudrisk/features/build.py`.
- `src/fraudrisk/pipeline.py`: `python -m fraudrisk.pipeline` runs load, staging, quality, features. Default data: 72,919 rows in each layer; features take about 4 s. Run twice: 0 new rows (idempotent).
- Tests: 37 pass with the database up (hand-computed windows, same-timestamp ties, merchant distinct cards, idempotent rebuild, no-leakage on generated and on dense data).
- The no-leakage test was checked by injecting 4 leaks on purpose. The first version missed them (sparse data; `alter` moved rows out of the merchant partition), so it was rebuilt with dense data and a new-card-per-row case. See learn note 04.
- Incident: tests ran on the dev database, TRUNCATEd it and left 36 extra rows in staging and features (72,955 instead of 72,919). Fixed: `tests/conftest.py` makes a separate `<db>_test` database. Dev counts are now identical before and after `pytest`.
- Decisions in DECISIONS (features as a full-rebuild table, `EXCLUDE GROUP`, separate test database). Learn note `docs/learn/04-sql-features-no-leakage.md`; 3 questions in INTERVIEW_BANK.
- NOT yet confirmed on GitHub: CI for these commits (the owner pushes). The `conftest.py` needs CREATEDB; the CI service user is the container superuser, so it should work.
- Run (bash): `docker compose up -d postgres`, then `set -a; . ./.env; set +a; python -m fraudrisk.pipeline; python -m pytest`.

## Next step (resume here)
**Phase 1, block 4: baselines and gradient boosting.** Present the plan first (it touches more than 2 files), then build.

Planned content:
- Read `features.transaction_features` into pandas. Temporal split (train on earlier days, validate on later days; never a random split).
- Baselines first: a rule-based baseline and logistic regression, so the gradient boosting model has something to beat.
- Gradient boosting (check current versions of scikit-learn and the library before pinning).
- Metrics for a rare class (1.5% fraud): PR-AUC, recall at a fixed false-positive rate. Accuracy is useless here. Report honestly that the data is synthetic.
- Features must not include `is_fraud`, `transaction_id` or `timestamp` as inputs.

Owner pending:
1. `git push` the block 3 commits and confirm CI is green.
2. Exercise: run `python -m fraudrisk.pipeline` twice, then `python -m pytest`, and check that the row counts in `raw`, `staging` and `features` stay 72,919 each time.

Rules that apply (owner decisions, see DECISIONS):
- After EACH block, give the owner the easy lesson in Portuguese (numbered ideas, problem then solution, real examples, "para fixar" exercise, 30-second English answer). Memory: `feedback-lessons-per-phase`.
- Do not propose cutting scope (mule ring, SHAP) when time is lost; extend the phase.
- After each commit, check `git ls-files` for what was actually committed (a clean `git status` is not proof; see the gitignore incident above).
- Claude may load `.env` inside a command to run DB tests, and must never print its values (memory `feedback-load-env-for-tests`).
- Phase 1 remaining blocks: 4 baselines and gradient boosting, 5 MLflow, calibration and SHAP, 6 closing (lessons, `/phase-gate`).

Owner exercise from block 1 (done on 2026-12-02): ran the generator, confirmed same seed gives identical data, different seed changes it.

## Known issues
- CI tests only Python 3.12; local machine uses 3.14 (see DECISIONS).
- No dependency lock file yet (planned with Docker in phase 2).
