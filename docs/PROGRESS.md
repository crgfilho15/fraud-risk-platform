# Progress

Last session: 2026-12-02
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

- Public repo created at https://github.com/crgfilho15/fraud-risk-platform and pushed by the owner. CI is green (run 46899543086). `START_HERE.md` removed.

## Phase 1, block 1 (2026-12-02): synthetic data generator, done
- `src/fraudrisk/data/generator.py` and `patterns.py`: seeded generator, 4 fraud patterns (card testing, account takeover, mule ring, unusual geo/amount). Default run: 72,919 rows, 1.53% fraud.
- 15 tests in `tests/test_generator.py` (repeatability, fraud rate, each pattern's signature, invalid config).
- `docs/FRAUD_PATTERNS.md`, learn note `docs/learn/02-synthetic-data-generator.md`.
- Incident: the first push of this block failed CI because `.gitignore` rule `data/` hid `src/fraudrisk/data/`. Fixed with `/data/` (commit 71b167e, CI green, run 46914879250). Lesson: check `git ls-files` after each commit.
- Minimum Python raised to 3.12 (numpy 2.5 needs it); CI follows. See DECISIONS.
- Run: `python -c "from fraudrisk.data.generator import generate; print(generate().head())"`

## Next step
Phase 1, block 2: Postgres in `docker-compose.yml`, `sql/migrations/001_schemas.sql` (raw, staging, features), `src/fraudrisk/config.py`, and an idempotent loader `src/fraudrisk/data/load.py`. Plan first (more than 2 files). CI will need a Postgres service for the DB tests. Give the owner the lesson for each block.

## Known issues
- CI tests only Python 3.12; local machine uses 3.14 (see DECISIONS).
- No dependency lock file yet (planned with Docker in phase 2).
