# Progress

Last session: 2026-12-04
Current phase: 3 (phases 0 and 1 closed by `/phase-gate`; phase 2 closed 2026-12-04, reviewer found no blockers and its findings were fixed)

## CV and LinkedIn line unlocked
Phase 1 unlocked this line (use it only after CI is green on the final phase 1 commit, see below):

> Built a fraud-detection pipeline with SQL features, temporal validation and MLflow tracking (synthetic data).

Phase 2 unlocked this line (use it only after CI is green on the final phase 2 commit `005f2e2` or a later one; the owner must push first, then check `gh run list --limit 3`):

> Served the model through a containerized FastAPI service with automated tests and CI (synthetic data).

Phase 2 gate (2026-12-04): both items met, evidence in `docs/ROADMAP.md`. Not claimable yet: orchestration, monitoring, cloud, LLM assistant.

Say "synthetic data" every time. Do not add numbers such as PR-AUC 0.97 to a CV: they show that the model recovers patterns I wrote, not real fraud. Not claimable yet: serving, Docker, orchestration, monitoring, cloud, LLM assistant.

Phase 1 gate (2026-12-03): all four items met, evidence in `docs/ROADMAP.md`. Reviewer follow-ups done: README results table, tests for `data_window`, `git_info`, `pick_learned_model` and test-split independence, notes on the validation-fitted threshold and on re-reading test. Reviewer items NOT done on purpose: the `.env.*` deny rule stays narrow (owner decision). CI confirmed green on the final phase 1 commit `274868f` (94 passed), so the CV line above can be used.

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
- Tests: 94 pass locally after the reviewer follow-ups (88 at the end of block 5, 66 at block 4). Learn note `docs/learn/06-mlflow-calibration-shap.md`; 4 questions in INTERVIEW_BANK; 3 decisions in DECISIONS.
- Checked on validation (block 6): per pattern, caught share at the calibrated threshold 0.92 to 0.99; the top SHAP reasons match the patterns, except that the mule ring is caught mostly through amount and card totals, not `merchant_cards_*`. `amount` appears in every pattern (generator shortcut). Written in README. Confirmed green on GitHub (run 47121984804, 88 passed): 1 min 24 s in total, of which `pip install` with MLflow and SHAP took 45 s and pytest 16 s. Acceptable.

## Phase 2, block 1 (2026-12-04): API and Docker stack, done, CI green (run 47323843909: `test` and `stack`)
- `src/fraudrisk/api/`: `schemas.py` (Pydantic contract), `service.py` (scoring + SHAP reasons, model loading), `main.py` (`GET /health`, `POST /score`, `create_app(loader)` factory). `/score` takes features already computed (decision in DECISIONS).
- Model loaded with `skops.io.load(..., trusted=TRUSTED_TYPES)` after `mlflow.artifacts.download_artifacts`. CORRECTION: the earlier note that `mlflow.sklearn.load_model` accepts `skops_trusted_types` was wrong for MLflow 3.18 (only `log_model` does).
- `tests/test_api.py`: 12 tests (schema equals FEATURES, 422 cases, fraud above normal, null ratio, latency about 35 ms per call). Total: 111 pass with the database up after the reviewer fixes.
- Real model through the API: 188 of 200 test-period frauds flagged and 0 of 200 normal rows flagged (synthetic data, threshold 0.073).
- `Dockerfile` (slim, non-root, editable install, 1.33 GB), `docker-compose.yml` (postgres, mlflow server with SQLite volume, one-shot `trainer`, api), `requirements.lock` (pip-compile in Linux, `make lock`), `.dockerignore`, `make up` and `make down`.
- Tested from a CLEAN CLONE (fresh folder, only `.env.example` copied, empty volumes): all four services OK in about 4 min, `/health` and `/score` answer. That test found a broken Dockerfile line (a literal backslash-n typed by `sed`), fixed. Bug found and fixed: `git_info()` crashed without the `git` binary (test added).
- CI got a `stack` job (build, `up`, call `/health` and `/score`). Confirmed green on GitHub (run 47323843909, 2 min 45 s): the stack also starts from a clean runner.
- Reviewer (2026-12-04) found no blockers. Fixed: ports now bound to 127.0.0.1, `HEALTHCHECK` in the Dockerfile, latest model version read with `order_by` and `max_results=1`, 4 new tests (skops round trip with `TRUSTED_TYPES`, type outside the list refused, empty registry, `_json_safe` with NaN). Noted, not changed: `MODEL_NAME` goes into a filter string (only the operator sets it); no concurrency test (see DECISIONS).
- Decisions in DECISIONS (phase order kept, features in the request, skops loading, Docker design). Learn note `docs/learn/07-api-docker-stack.md`; 3 questions in INTERVIEW_BANK. README updated (what runs, how to run the stack).
- Run: `cp .env.example .env && docker compose up --build`, then `curl localhost:8000/health`.

## Next step (resume here)
**Phase 3: orchestration and monitoring (Airflow, then Evidently).**
0. Owner: `git push`, then `gh run list --limit 3` to confirm CI is green on `005f2e2`. Only then use the phase 2 CV line.
1. Present the plan for phase 3 (it touches many files) and record the decisions in DECISIONS. Questions to settle in the plan: Airflow in the same compose or a separate one (it is heavy; check the current stable version and the official compose file), what the DAG does (build features, retrain, evaluate against the current model, promote only if better, using the MLflow registry alias), and how to simulate drift for Evidently.
2. First small step: a DAG with one task that runs `python -m fraudrisk.pipeline`, with a test that imports the DAG without errors.

Owner pending (exercises):
1. Block 4: run `python -m fraudrisk.models.train`, change `COST_FN` from 10 to 1, run again, undo with `git checkout src/fraudrisk/models/train.py`.
2. Block 5: run `python -m fraudrisk.models.experiment` twice and compare the runs in `mlflow ui --backend-store-uri sqlite:///mlflow.db` (done once on 2026-12-03).
3. Block 3: run the pipeline twice and check that counts stay at 72,919.

Rules that apply (owner decisions, see DECISIONS):
- After EACH block, give the owner the easy lesson in Portuguese (numbered ideas, problem then solution, real examples, "para fixar" exercise, 30-second English answer). Memory: `feedback-lessons-per-phase`.
- Do not propose cutting scope when time is lost; extend the phase.
- After each commit, check `git ls-files` for what was actually committed.
- Claude may load `.env` inside a command to run DB tests, and must never print its values (memory `feedback-load-env-for-tests`).
- Warnings in tool output are not noise until checked (a MLflow warning in block 5 was a real defect).

Owner exercise from block 1 (done on 2026-12-02): ran the generator, confirmed same seed gives identical data, different seed changes it.

## Known issues
- CI tests only Python 3.12; local machine uses 3.14 (see DECISIONS).
- Each `docker compose up` registers one more model version (trainer is not skipped if a model exists).
- Images built by the trainer have `git_commit=unknown` (no git in the image).
- `/score` has no authentication or rate limit, and trusts the caller's features.
