# Roadmap

Current phase: 3

Time: 8 to 10 hours per week, thesis first. Pause 21 Dec to 4 Jan. If a week is lost, extend the phase; do not cut planned items such as the mule ring pattern or SHAP (owner decision, 2026-12-02). Each phase ends in a working, publishable state and unlocks a true CV line.

## Phase 0: scaffold (week of 2 Dec)
- [x] Package installs with `pip install -e ".[dev]"`; ruff and pytest pass locally
- [x] CI green on GitHub (run 46899543086, 2026-12-02)
- [x] README states goal, synthetic-data limit and how to run
- [x] Learn note 01: repo, packaging, CI

## Phase 1: data and model (to mid Jan)
- [x] Seeded generator with documented fraud patterns, loaded to Postgres (raw, staging, features) (72,919 rows in each layer, 2026-12-03)
- [x] SQL window features with a no-leakage test and data-quality checks (7 quality checks; leakage tests checked by injecting 4 leaks)
- [x] Baselines (rule, logistic) and gradient boosting, temporal split, PR-AUC, cost-based threshold (test PR-AUC 0.635, 0.818, 0.970)
- [x] MLflow runs and registered model; honest results table in README (model `fraud-gradient-boosting`, results table in README)
- CV line unlocked: "Built a fraud-detection pipeline with SQL features, temporal validation and MLflow tracking (synthetic data)."

## Phase 2: serving and containers (to end Jan)
- [x] FastAPI `/health` and `/score` with reasons, tests (16 API tests, 111 in total; 422 on invalid input; about 35 ms per call; real model flags 188 of 200 test-period frauds and 0 of 200 normal rows, synthetic data)
- [x] Dockerfile and docker compose (api, postgres, mlflow) working from a clean clone (fresh clone of commit 005f2e2, only `.env.example` copied, empty volumes: 4 services OK, `/health` 200, `/score` flagged, invalid input 422, 2026-12-04; CI job `stack` green on 47323843909)
- CV line unlocked: "Served the model through a containerized FastAPI service with automated tests and CI."

## Phase 3: orchestration and monitoring (Feb)
- [ ] Airflow DAG: build features, retrain, evaluate, promote only if better
- [ ] Evidently drift report on simulated drift
- CV line: "Orchestrated retraining with Airflow and monitored data drift."

## Phase 4: cloud (Mar)
- [ ] Image in ECR, running on one AWS compute target, data in S3, least-privilege IAM
- [ ] Minimal Terraform plus runbook and cost note (owner runs apply)
- CV line: "Deployed the service on AWS with Terraform."

## Phase 5: LLM analyst assistant (Mar to Apr)
- [ ] Tool-calling agent over the API and database
- [ ] RAG over self-written policy docs with cited sources
- [ ] 40 to 60 case eval set, runner, scorer, error log
- CV line: "Built an LLM analyst assistant with tool calling, RAG and a measured evaluation."

## Phase 6: polish and optional (Apr to May)
- [ ] README with architecture diagram, results and limits; short demo
- [ ] Optional: Spark comparison on the same task; MCP server for the tools
- [ ] `/interview-drill` on everything built
