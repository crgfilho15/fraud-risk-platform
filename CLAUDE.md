# fraud-risk-platform

An end-to-end, production-style fraud detection system: synthetic transaction data, SQL features, a tested ML model, a scoring API, orchestration, cloud deploy and an LLM analyst assistant. Public GitHub portfolio repo, built from scratch, whose purpose is to get the owner hired as ML Engineer, Data Engineer or backend engineer (fintech first) within a few months.

## Who the owner is
Carlos Roberto Garcia, Brazilian living in Portugal. MSc in Data Science and Engineering (UTAD), thesis due mid-2027, which has priority over this project. Former software engineer, now a research fellow. Strong in Python and classical ML. Little production experience: Docker, CI, cloud, orchestration, serving and LLM apps are what this repo must teach. English is B1: keep English explanations short and simple. Available time: 8 to 10 hours per week. Machine is Windows: assume WSL2 Ubuntu and Docker Desktop; keep commands cross-platform (every Makefile target has a `python -m` equivalent).

## How to work (most important)
1. Never ask the owner questions while building. When something is ambiguous, choose the most standard option, add it to `docs/DECISIONS.md` with the alternatives and the reason, and continue. Stop only for: a paid or destructive action, a missing secret, or a change outside this repo.
2. Teach as you build. Before each step write 2 to 3 lines in Portuguese: what you are about to do and why. After each milestone, write a note in `docs/learn/` using `docs/learn/_TEMPLATE.md` so the owner can explain it in an interview or redo it in a technical test. Notes are in Portuguese; the 30-second answer and the interview Q&A are also in simple English.
3. Everything must be explainable by the owner. Prefer simple, standard, well-known tools over clever ones. If you use a concept, explain it in the note. Never leave magic code.
4. Keep the repo resumable. At the end of every session update `docs/PROGRESS.md` (done, what runs now, exact next step, known issues) and commit. The owner gets lost easily; this file is the single source of "where are we".
5. Work only inside the current phase (`Current phase` in `docs/ROADMAP.md`). Do not start later phases early.
6. Plan before coding anything touching more than 2 files. Small commits, one concern each, imperative messages. Do not push; the owner pushes.

## Honesty rules (the repo is public and will be read by recruiters)
- Data is synthetic. Say so in the README and report limits honestly: scores on synthetic data do not transfer to real fraud. Failures and trade-offs go in the docs.
- The README may claim only what exists and runs. Do not add a skill, tool or result to the README until it is built and tested.
- Never mention or use data, names or numbers from the owner's employers, university research partners or any private project. No secrets in git. Keys live in `.env` (see `.env.example`).

## Stack
Python 3.11+, PostgreSQL, SQL window functions, scikit-learn and gradient boosting, MLflow, FastAPI, Pydantic, Docker and Docker Compose, GitHub Actions, Airflow, Evidently, AWS with minimal Terraform, an LLM SDK called directly, RAG with pgvector or Chroma. Check current stable versions before pinning; do not rely on memory.

## Commands
- Setup: `python -m venv .venv`, activate, `pip install -e ".[dev]"`
- Test: `python -m pytest`
- Lint and format: `ruff check .` and `ruff format .`
- Stack (from phase 2): `docker compose up --build`
- Done means: tests pass, ruff clean, CI green, docs/PROGRESS.md updated, learn note written.

## Layout
`src/fraudrisk/` (package: `data/`, `features/`, `models/`, `api/`, `assistant/`), `sql/`, `pipelines/`, `infra/`, `eval/`, `tests/`, `docs/`. Create folders when a phase needs them.

## Where things live
Phases and gates: `docs/ROADMAP.md`. Why this project: `docs/WHY.md`. Progress: `docs/PROGRESS.md`. Decisions: `docs/DECISIONS.md`. Learning notes: `docs/learn/`. Interview bank: `docs/INTERVIEW_BANK.md`. Path-scoped rules: `.claude/rules/`. Skills: `/status`, `/session-end`, `/explain`, `/interview-drill`, `/phase-gate`. Subagent `reviewer` (read-only): run it on the diff before each phase-gate commit.
