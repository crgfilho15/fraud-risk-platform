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
- Confirmed green on GitHub (run 47095072888, 37 passed, 0 skipped): the separate test database is created fine by the CI service user.
- Run (bash): `docker compose up -d postgres`, then `set -a; . ./.env; set +a; python -m fraudrisk.pipeline; python -m pytest`.

## Phase 1, block 4 (2026-12-03): baselines and gradient boosting, done locally
- `src/fraudrisk/models/`: `dataset.py` (explicit `FEATURES` list, temporal split train < 20 Feb <= validation < 12 Mar <= test), `metrics.py` (PR-AUC, recall at fixed precision, cost threshold), `estimators.py` (hand-written rule, logistic regression, HistGradientBoosting), `train.py`.
- Run: `python -m fraudrisk.models.train` (database up, `.env` loaded).
- Result on synthetic data, PR-AUC validation / test: rule 0.684 / 0.635, logistic regression 0.879 / 0.818, gradient boosting 0.971 / 0.969 (fraud rate 1.81 percent). Gradient boosting beats both baselines and is chosen on validation. The score mostly shows that the model learns the patterns the owner wrote; it does not transfer to real fraud.
- Tests: 66 pass with the database up. Models and metrics tests need no database.
- README updated with what exists and the caveat.
- Decisions in DECISIONS (three-way split, whitelist and no tuning, cost 10 to 1 as an assumption, HistGradientBoosting instead of XGBoost). Learn note `docs/learn/05-baselines-and-gradient-boosting.md`; 3 questions in INTERVIEW_BANK.
- Open observation: the weekly fraud rate varies from 0.6 to 2.7 percent (bursts), and the train part has 1.30 percent against 1.81 for validation and test. Cause not investigated.
- Confirmed green on GitHub (run 47098159885, 66 passed, 0 skipped; scikit-learn installs fine in CI).

## Phase 1, block 5 (2026-12-03): MLflow, calibration and SHAP, done locally
- `models/calibration.py` (Platt or isotonic, chosen on validation; Brier; reliability table; `CalibratedScorer`), `models/explain.py` (SHAP top reasons), `models/experiment.py` (whole run), `models/tracking.py` (MLflow). MLflow 3.18.0, SHAP 0.54.1, matplotlib pinned as lower bounds. Store: `mlflow.db` (SQLite, in `.gitignore`).
- Result on test, read once: Platt chosen; ECE 0.0024 to 0.0009; Brier 0.0028 to 0.0024; calibrated cost threshold 0.073 (theory 1/11 = 0.091); cost 225 against 2960 if nothing is flagged.
- Bug found by the new additivity test: SHAP did not add up (error about 22 log-odds) with native categorical splits. Fixed by reading categories as integer codes (validation PR-AUC 0.973 against 0.971). SHAP reasons printed before the fix were discarded. Block 4 numbers moved only in the third decimal (test 0.969 to 0.970); learn note 05 corrected.
- Isotonic collapsed 155 scores into 6 values on a toy table and PR-AUC fell 0.997 to 0.957 (ties); covered by a test.
- Tests: 88 pass locally (was 66). Learn note `docs/learn/06-mlflow-calibration-shap.md`; 4 questions in INTERVIEW_BANK; 3 decisions in DECISIONS.
- Checked on validation (block 6): per pattern, caught share at the calibrated threshold 0.92 to 0.99; the top SHAP reasons match the patterns, except that the mule ring is caught mostly through amount and card totals, not `merchant_cards_*`. `amount` appears in every pattern (generator shortcut). Written in README. Confirmed green on GitHub (run 47121984804, 88 passed): 1 min 24 s in total, of which `pip install` with MLflow and SHAP took 45 s and pytest 16 s. Acceptable.

## Next step (resume here)
**Phase 1, block 6: closing.** Give the block 5 lesson, check CI time after the push, optionally look at which patterns the SHAP reasons cover, run the `reviewer` subagent on the phase diff, then `/phase-gate`. The planned content below was block 5 and is done (kept for reference).

Planned content (from `.claude/rules/ml.md`):
- MLflow: log params, metrics, data window and git commit for every run; register the chosen model. Check the current MLflow version before pinning. Keep the tracking store local (a folder or SQLite) and out of git.
- Calibration: check that predicted probabilities match real frequencies (reliability curve, Brier score). `class_weight="balanced"` pushes probabilities up, so expect miscalibration. Fit the calibrator on validation, never on test.
- Explanations: SHAP (or feature importance) so the future API can return top reasons. Check that the top features make sense against `docs/FRAUD_PATTERNS.md`.
- Optional check of the open observation above.

Owner pending:
1. (done 2026-12-03: pushed, CI green)
2. Exercise (block 4): run `python -m fraudrisk.models.train`, then change `COST_FN` in `models/train.py` from 10 to 1 and run again. See how the chosen threshold and the cost change. Then undo it with `git checkout src/fraudrisk/models/train.py`.

3. Exercise (block 5): run `python -m fraudrisk.models.experiment` twice, open `mlflow ui --backend-store-uri sqlite:///mlflow.db`, compare the two runs, and find the registered model `fraud-gradient-boosting` (two versions).

Rules that apply (owner decisions, see DECISIONS):
- After EACH block, give the owner the easy lesson in Portuguese (numbered ideas, problem then solution, real examples, "para fixar" exercise, 30-second English answer). Memory: `feedback-lessons-per-phase`.
- Do not propose cutting scope (mule ring, SHAP) when time is lost; extend the phase.
- After each commit, check `git ls-files` for what was actually committed (a clean `git status` is not proof; see the gitignore incident above).
- Claude may load `.env` inside a command to run DB tests, and must never print its values (memory `feedback-load-env-for-tests`).
- Phase 1 remaining blocks: 6 closing (lessons, `/phase-gate`).

Owner exercise from block 1 (done on 2026-12-02): ran the generator, confirmed same seed gives identical data, different seed changes it.

## Known issues
- CI tests only Python 3.12; local machine uses 3.14 (see DECISIONS).
- No dependency lock file yet (planned with Docker in phase 2).
