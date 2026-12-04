# Decisions
Claude records every choice it makes without asking, so the owner can explain it later.

Entry template:
## YYYY-MM-DD: title
- Context:
- Options: A / B / C
- Chosen:
- Why:
- Trade-off:

---

## 2026-12-02: Keep the starter-kit scaffold, harden it
- Context: the repo already had pyproject.toml, Makefile, CI, a smoke test and .gitignore.
- Options: A) rewrite from scratch / B) validate the existing files and fix only what is wrong
- Chosen: B.
- Why: it installed, passed pytest and ruff on the first run. Rewriting would add risk and no value.
- Trade-off: we inherit the kit's choices (setuptools, src layout) instead of picking our own.

## 2026-12-02: setuptools with src layout
- Context: the package needs to be installable with `pip install -e ".[dev]"`.
- Options: A) setuptools / B) hatchling / C) poetry or uv
- Chosen: A, as already configured.
- Why: most standard and widely known; no extra tool to install or explain.
- Trade-off: no lock file. Dependencies get lower bounds only. Reproducible pins come later with Docker (phase 2).

## 2026-12-02: Update GitHub Actions to current versions and add format check
- Context: CI used actions/checkout@v4 and setup-python@v5. Latest releases (checked with `gh api`) are v7.0.1 and v7.1.0.
- Options: A) keep old majors / B) move to v7 and pin the major tag / C) pin full commit SHAs
- Chosen: B.
- Why: CLAUDE.md says check current versions before pinning. Major tags are readable and receive security fixes.
- Trade-off: SHA pinning is safer against supply-chain attacks but harder to read and update. Revisit in phase 4.
- Also: CI now runs `ruff format --check`, so unformatted code fails the build (same rule as local `ruff format .`).

## 2026-12-02: Local Python is 3.14, CI is 3.11 (superseded: CI is now 3.12, see below)
- Context: the owner machine has Python 3.14.1; `requires-python` is `>=3.11`.
- Options: A) CI on 3.11 only / B) matrix 3.11 and 3.14
- Chosen: A for now.
- Why: 3.11 is the minimum we promise; local runs already cover a newer version. A matrix doubles CI time for no phase-0 benefit.
- Trade-off: a bug only on 3.12 or 3.13 would not be caught. Add a matrix if we depend on libraries with version-specific behavior.

## 2026-12-02: Phase 1 scope is not cut when time is lost (owner decision)
- Context: the phase 1 plan said "cut scope (e.g. mule ring or SHAP) if a week is lost".
- Options: A) cut scope inside the phase / B) keep the full scope and extend the phase
- Chosen: B, by the owner.
- Why: the mule ring pattern and SHAP are the parts that teach the most and make the project stronger in interviews.
- Trade-off: the phase may end later than mid January. Work is still done in order, one block at a time.

## 2026-12-02: Minimum Python becomes 3.12 (supersedes "CI is 3.11")
- Context: phase 1 needs numpy and pandas. Checked on PyPI: numpy 2.5.5 needs Python >= 3.12; pandas 3.1.2 needs >= 3.11.
- Options: A) keep 3.11 and use older numpy/pandas / B) raise the minimum to 3.12 and use current versions
- Chosen: B. `requires-python >=3.12`, CI on 3.12, ruff target py312, `numpy>=2.5`, `pandas>=3.1`.
- Why: CLAUDE.md says "3.11+", so 3.12 is allowed. CI and the local machine (3.14) now run the same library versions, and we avoid old pandas behavior that changed in 3.x.
- Trade-off: people on Python 3.11 cannot install the project. Fine for a portfolio repo.

## 2026-12-02: Keep the empty eval/questions.jsonl from the kit
- Context: the reviewer noticed `eval/questions.jsonl` is empty, and phase 5 owns the evaluation set.
- Options: A) delete it / B) keep it as an empty placeholder
- Chosen: B.
- Why: it is part of the starter kit layout, has no content and no code uses it. Deleting and recreating it later adds noise.
- Trade-off: an empty file in the repo. Nothing is claimed about evaluation until phase 5.

## 2026-12-02: No config.py yet
- Context: python-style says config lives in `src/fraudrisk/config.py`.
- Chosen: do not create it in phase 0.
- Why: nothing reads configuration yet; an empty module would be magic code. Create it in phase 1 with the first database setting.

## 2026-12-03: Postgres 18 image, psycopg 3 with plain SQL
- Context: phase 1 block 2 needs a database and a Python driver.
- Options: A) postgres:16 or 17 / B) postgres:18; driver: psycopg 3, psycopg2 or SQLAlchemy
- Chosen: `postgres:18` and `psycopg[binary]>=3.3` (3.3.9 on PyPI on this date), plain SQL, no ORM.
- Why: 18 is the current major on Docker Hub (a web search showed it; the page was a cached snapshot, so re-check before a production pin). psycopg 3 is the maintained driver. Plain SQL is what the owner must explain in interviews and what the feature step (window functions) needs anyway.
- Trade-off: Postgres 18 stores data under `/var/lib/postgresql` (not `.../data`), so the compose volume uses that path. No ORM means a little more hand-written SQL.

## 2026-12-03: The loader applies migrations, not docker-entrypoint-initdb.d
- Context: migrations in `sql/migrations/` must run locally (Compose) and in CI (a `services:` container).
- Options: A) mount the folder into `docker-entrypoint-initdb.d` / B) `apply_migrations()` in Python
- Chosen: B. Every migration uses `IF NOT EXISTS`, so it is safe to re-run.
- Why: initdb.d runs only when the volume is first created, so a new migration would be silently skipped on an existing volume. It also does not exist in CI. One code path for both.
- Trade-off: no migration history table yet. If a migration ever needs to run only once (for example an ALTER), add a `schema_migrations` table first.

## 2026-12-03: Deny rule `.env.*` replaced by specific names
- Context: `Read(./.env.*)` also blocked `.env.example`, which is public, has no secrets and is needed to explain setup. The owner asked to remove the block.
- Chosen: keep `Read(./.env)`, `Read(./.env.local)` and `Read(./.env.production)` denied; drop the wildcard.
- Why: deny rules have no exceptions, so a wildcard cannot protect `.env` variants and allow `.env.example` at once.
- Trade-off: a secrets file with another name (for example `.env.staging`) is not protected by this rule. Add it to the list if one is created.

## 2026-12-03: Features are a table rebuilt in full, not a view and not incremental
- Context: `features.transaction_features` needs window functions over 1 h, 24 h and 7 d.
- Options: A) view / B) table rebuilt in full (TRUNCATE + INSERT in one transaction) / C) incremental insert of new rows
- Chosen: B.
- Why: training reads the table many times and a view would recompute the windows on each read. Incremental (C) is only correct if new rows are always newer than all existing ones; a late-arriving row would leave other rows' features stale. The full rebuild takes about 4 s for 73 thousand rows.
- Trade-off: cost grows with data size. For millions of rows, partition by day and rebuild only affected days.

## 2026-12-03: Windows use EXCLUDE GROUP so only strictly earlier rows count
- Context: a feature must be computable at scoring time, when only the past is known.
- Options: A) window ends at `1 microsecond PRECEDING` / B) `CURRENT ROW EXCLUDE GROUP`
- Chosen: B.
- Why: `EXCLUDE GROUP` removes the current row and every row with the same timestamp, so ties cannot leak into each other. It is also easier to read. Distinct cards per merchant cannot use `count(DISTINCT)` in a window, so a `LATERAL` subquery with `s.timestamp < t.timestamp` does it.
- Trade-off: two transactions at the exact same second do not see each other. Safe and slightly conservative.

## 2026-12-03: DB tests run in a separate database (supersedes "tests use the dev database")
- Context: tests TRUNCATE tables. Running `pytest` on the development database erased the loaded data, and a test left 36 rows in `staging` and `features`.
- Options: A) clean up after each test / B) separate database `<POSTGRES_DB>_test` created by `tests/conftest.py`
- Chosen: B.
- Why: with A, a crash between the test and its cleanup still pollutes the dev data. With B the dev database is never touched. Verified: row counts (72,919 / 72,919 / 72,919) are identical before and after `pytest`.
- Trade-off: the DB user needs the CREATEDB right. True for the local container and for the CI service.

## 2026-12-03: Split in three by date: train until 19 Feb, validation 20 Feb to 11 Mar, test from 12 Mar
- Context: `.claude/rules/ml.md` asks for train < validation < test, never shuffled, and no tuning on test.
- Options: A) two parts (train and validation) / B) three parts by date, about 50, 20 and 20 days
- Chosen: B (`VALID_START`, `TEST_START` in `models/dataset.py`). Rows: 40,279 / 16,294 / 16,346; frauds: 522 / 295 / 296.
- Why: validation chooses the model and the threshold; test is read once. 20 days of test still has about 300 frauds, enough for a stable number.
- Trade-off: the fraud rate differs per part (1.30, 1.81, 1.81 percent) because frauds come in bursts; weekly rates in the data go from 0.6 to 2.7 percent. Absolute PR-AUC values are therefore not exactly comparable across parts. Cause of the lower train rate was not investigated further.

## 2026-12-03: Model inputs are a whitelist; no tuning; class weights for imbalance
- Chosen: `FEATURES` is an explicit list in `models/dataset.py`. Both learned models use `class_weight="balanced"`, scikit-learn defaults and a fixed seed (42). No hyperparameter search yet.
- Why: a whitelist means a new column in the table never becomes a feature by accident (identifier, timestamp and label are excluded on purpose, and a test checks it). Class weights are the simple first answer to 1.5 percent fraud, as the ML rules ask. Tuning is left out so that the comparison is clean; if it is added later it happens on validation only.
- Trade-off: defaults may leave some performance unused. On this synthetic data the result is already very high, so more tuning would add little information.

## 2026-12-03: Cost-based threshold with an assumed 10 to 1 cost
- Context: the ML rules want a threshold based on cost (a missed fraud costs more than a false alarm).
- Chosen: `COST_FN = 10`, `COST_FP = 1` in relative units, chosen on validation (`threshold_by_cost`), then applied unchanged to test.
- Why: a real bank would use real money figures (amount lost, review cost). We have none, so 10 to 1 is a labelled assumption, easy to change in one place.
- Trade-off: the cost numbers in the tables are in made-up units; only the comparison between models is meaningful.

## 2026-12-03: scikit-learn HistGradientBoosting instead of XGBoost or LightGBM
- Options: A) `HistGradientBoostingClassifier` (scikit-learn 1.9.1) / B) XGBoost / C) LightGBM
- Chosen: A.
- Why: no extra dependency, handles missing values, fast enough for 73 thousand rows, and the owner can explain it with the same API as the baselines.
- Trade-off: XGBoost and LightGBM are more common on job descriptions. Swapping is easy later because the model sits behind one `Pipeline`.

## 2026-12-03: Gradient boosting reads categories as plain integer codes (changes block 4)
- Context: in block 5 a test showed that SHAP's `TreeExplainer` does not add up (base value plus contributions differ from the model margin by about 22 log-odds) when the model uses native categorical splits (`categorical_features`). Numeric-only trees were exact (error 1e-13).
- Options: A) keep native categories and explain with the slow model-agnostic `PermutationExplainer` / B) read the integer codes as numbers and keep the fast, exact `TreeExplainer` / C) one-hot encode
- Chosen: B. Checked on VALIDATION only: PR-AUC 0.973 (B) against 0.971 (A). Test PR-AUC moved from 0.969 to 0.970.
- Why: an API must explain a transaction in milliseconds and the explanation must add up to the score. There are only 7 merchant categories and 9 countries, so little is lost.
- Trade-off: the integer codes give the categories an arbitrary order; trees can still isolate any level with a few splits. With many levels (thousands of merchants) this would need target or hash encoding.
- Honesty note: the test period was read again after this change (0.969 to 0.970), as it has been in every re-run of the pipeline. The choice itself was made on validation only; nothing was chosen by looking at test. SHAP reasons printed before this fix were wrong and were thrown away. The additivity test (`tests/test_explain.py`) now guards this.

## 2026-12-03: MLflow with a local SQLite store, tracked by commit; model files saved with skops
- Options: A) file store in `mlruns/` / B) SQLite file `mlflow.db` / C) MLflow server in Docker now
- Chosen: B (`MLFLOW_TRACKING_URI`, default `sqlite:///mlflow.db`, read in `config.py`). The model registry needs a database store, and the file store is being phased out. `mlflow.db`, `mlruns/` and `mlartifacts/` are in `.gitignore`. A server comes with Docker in phase 2.
- MLflow 3.18 saves sklearn models with skops and refuses unknown types. Instead of switching to pickle I list the trusted types (our two classes and scikit-learn internals). Rule: only load model files this project made.
- Each run logs: seed, costs, split dates, rows, dates and fraud rate per split, calibration method, commit and dirty flag, validation and test metrics, reliability plot, SHAP importance, example reasons, and the registered model `fraud-gradient-boosting`.
- Trade-off: runs on a dirty working tree are tagged `git_dirty=True` instead of blocked.

## 2026-12-03: Calibration: Platt or isotonic chosen on validation, fitted on validation, reported on test once
- Context: `class_weight="balanced"` makes raw scores over-state risk, so they are not probabilities.
- Chosen: `choose_method` fits each method on the first half of validation and measures Brier on the second half (time order kept); the winner is refitted on all of validation. The cost threshold is then picked on the calibrated validation probabilities.
- Result on synthetic data: Platt won. Test ECE 0.0024 to 0.0009, Brier 0.0028 to 0.0024. The bands in the middle have only 10 to 30 rows, so they are noisy.
- Isotonic is a staircase: on small data it merged 155 distinct scores into 6 values and PR-AUC fell from 0.997 to 0.957 on a toy table (ties destroy ranking detail). A test documents this.
- Known limit: the cost threshold is picked on the same validation rows that fit the calibrator, so it is a little optimistic. Test is untouched, so the reported test cost is honest.
- Trade-off: Platt assumes a sigmoid shape. With real data and thousands of frauds isotonic could win; the code chooses by data, not by taste.

## 2026-12-04: Phase order kept (Airflow and AWS before the LLM assistant)
- Context: another AI suggested moving phase 5 (LLM and RAG) right after phase 2 because LLM skills are in demand.
- Options: A) keep the order / B) move phase 5 up / C) build only a minimal tool-calling slice after phase 2.
- Chosen: A. The assistant calls the API and the database, so it is better on top of a solid, monitored and deployed service. The target roles (fintech ML, data and backend engineer) also ask for orchestration, drift monitoring and deployment, which are the owner's real gaps. The riskiest phase (an evaluation set of 40 to 60 cases) stays last, where a delay costs least.
- Revisit if: the owner starts applying before March. Then option C (a minimal slice) is the way, not a full reorder.

## 2026-12-04: `/score` takes the features already computed, not the raw transaction
- Options: A) features in the request / B) raw transaction, the API computes the window features in SQL / C) the API reads precomputed features by `transaction_id`.
- Chosen: A. B would need the full card, device and merchant history in the database at request time and tie the API to Postgres. C needs a feature store.
- Trade-off and honesty: in production the features must come from one shared place (a feature store or the same SQL as training), or training and serving drift apart (training-serving skew). The API trusts the caller. `tests/test_api.py` checks that the request schema and the model's `FEATURES` list are identical.
- Unknown categories (a country or category not in the generator lists) get 422, not a silent guess. The model would treat them as missing, which hides a data problem.

## 2026-12-04: The model is loaded with skops and OUR list of trusted types, not `mlflow.sklearn.load_model`
- Context: in MLflow 3.18 `load_model` has no `skops_trusted_types` argument (an earlier note in PROGRESS was wrong). It reads the trusted types from the model's own MLmodel file, and refuses to load unless `MLFLOW_ALLOW_MODEL_CODE_EXECUTION` is set. A forged model could list dangerous types itself.
- Options: A) set the env flag and use `load_model` / B) download the artifact and call `skops.io.load(path, trusted=TRUSTED_TYPES)`.
- Chosen: B (`api/service.py`). The allow-list is a constant in our code, so skops refuses any type outside it, and no global "allow code execution" switch is needed.
- Limit: the list still contains scikit-learn internals (see the comment in `tracking.py`). Only load files this project wrote.

## 2026-12-04: Docker stack design (one image, MLflow server with SQLite volume, one-shot trainer)
- One image for api, mlflow and trainer (same code and pins, different command). `requirements.lock` is built with pip-compile inside `python:3.12-slim` (`make lock`), so it matches the image, not the Windows machine. Runtime dependencies only.
- MLflow backend: SQLite file in a volume, with `--serve-artifacts` (clients upload model files over HTTP). Alternative: Postgres backend, better for several writers; not needed for one writer.
- `trainer` runs pipeline and experiment once per `up` and registers one more model version; the api loads the latest at startup. Alternative: train only if no model exists. Skipped for simplicity; the cost is version churn.
- Editable install (`pip install -e .`) in the image because the code finds `sql/` relative to its own file.
- Single stage, 1.33 GB: almost all of it is mlflow, shap and scikit-learn wheels, so multi-stage would remove little. Non-root user `app`, no secrets in the image (`.env` is in `.dockerignore`; compose passes variables at run time).
- Known limit: no `git` in the image, so MLflow runs made by the trainer have `git_commit=unknown`. A build argument with the commit would fix it.
- Concurrency: `/score` is a normal `def`, so FastAPI runs it in a thread pool and all requests share one model and one SHAP explainer. Prediction only reads them, so it should be safe, but no test sends parallel requests. Check this before any load test or before running several workers.
- Network: compose publishes ports on 127.0.0.1 only. MLflow has no login and `.env.example` has a placeholder password; change it before exposing anything beyond the owner's machine.
