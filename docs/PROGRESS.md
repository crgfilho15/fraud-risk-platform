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
- CI got a `services: postgres` block. NOT yet confirmed on GitHub: the owner must push and check the run.
- Decisions in DECISIONS (Postgres 18 and psycopg 3, loader applies migrations, `.env.*` deny rule narrowed). Learn note `docs/learn/03-postgres-ingestion.md`; 3 questions in INTERVIEW_BANK.
- Not yet run by hand: `python -m fraudrisk.data.load` on the full default dataset (72,919 rows). Tests only load a small one. This is the owner exercise below.
- Run (bash): `docker compose up -d postgres`, then `set -a; . ./.env; set +a; python -m pytest`.

## Next step (resume here)
**Phase 1, block 3: SQL features and the no-leakage test.** Present the plan first (it touches more than 2 files), then build.

Planned content (from `.claude/rules/data-sql.md`):
- `staging` layer: typed and cleaned view or table built from `raw.transactions`, plus data-quality checks (nulls, duplicates, ranges) that fail loudly.
- `features` layer with window functions over time: counts and sums over the last 1 h, 24 h and 7 d per card, device and merchant (the merchant features are what catch the mule ring).
- Every feature uses only past rows. Write a test that proves no future leakage (for example, change a future row and check that earlier features do not change).
- A new migration file `003_...sql`; run it through `apply_migrations`.

Owner pending:
1. `git push`, then confirm CI is green with the Postgres service (first run of DB tests on GitHub).
2. Exercise: `docker compose up -d postgres`, load the variables, run `python -m fraudrisk.data.load` twice, and check `docker compose exec postgres psql -U <user> -d <db> -c "select count(*) from raw.transactions"`. Expect the same count both times.

Rules that apply (owner decisions, see DECISIONS):
- After EACH block, give the owner the easy lesson in Portuguese (numbered ideas, problem then solution, real examples, "para fixar" exercise, 30-second English answer). Memory: `feedback-lessons-per-phase`.
- Do not propose cutting scope (mule ring, SHAP) when time is lost; extend the phase.
- After each commit, check `git ls-files` for what was actually committed (a clean `git status` is not proof; see the gitignore incident above).
- Phase 1 remaining blocks: 2 Postgres and ingestion, 3 SQL features and no-leakage test, 4 baselines and gradient boosting, 5 MLflow, calibration and SHAP, 6 closing (lessons, `/phase-gate`).

Owner pending: `git push` for the latest local commits, then confirm CI green.

Owner exercise from block 1 (done on 2026-12-02): ran the generator, confirmed same seed gives identical data, different seed changes it.

## Known issues
- CI tests only Python 3.12; local machine uses 3.14 (see DECISIONS).
- No dependency lock file yet (planned with Docker in phase 2).
