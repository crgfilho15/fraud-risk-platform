# Progress

Last session: 2026-12-02
Current phase: 0

## Done
- Validated the starter-kit scaffold: package installs, `pytest` (1 test), `ruff check` and `ruff format --check` pass locally (Python 3.14.1, pytest 9.2.0, ruff 0.17.6).
- CI updated: `actions/checkout@v7`, `actions/setup-python@v7` (checked with `gh api`), pip cache, and `ruff format --check`.
- Dev dependencies got lower bounds (`pytest>=9.0`, `ruff>=0.17`).
- README rewritten: goal, synthetic-data limit, status, how to run.
- Decisions recorded in `docs/DECISIONS.md` (5 entries).
- Learn note `docs/learn/01-repo-packaging-ci.md` and 3 questions added to `docs/INTERVIEW_BANK.md`.

## What runs now
```
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m pytest
ruff check .
ruff format --check .
```

## Next step
1. Owner: create an empty PUBLIC repo `fraud-risk-platform` on GitHub, then `git remote add origin <url>` and `git push -u origin main`.
2. Owner: open the Actions tab and confirm the `ci` workflow is green. Then tick "CI green on GitHub" in `docs/ROADMAP.md`.
3. Owner: delete `START_HERE.md` (it says so itself).
4. Then run `/phase-gate` to close phase 0 and start phase 1 (synthetic data generator).

## Known issues
- CI has never run yet; it is only confirmed after the first push.
- CI tests only Python 3.11; local machine uses 3.14 (see DECISIONS).
- No dependency lock file yet (planned with Docker in phase 2).
