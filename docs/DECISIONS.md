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

## 2026-12-02: Local Python is 3.14, CI is 3.11
- Context: the owner machine has Python 3.14.1; `requires-python` is `>=3.11`.
- Options: A) CI on 3.11 only / B) matrix 3.11 and 3.14
- Chosen: A for now.
- Why: 3.11 is the minimum we promise; local runs already cover a newer version. A matrix doubles CI time for no phase-0 benefit.
- Trade-off: a bug only on 3.12 or 3.13 would not be caught. Add a matrix if we depend on libraries with version-specific behavior.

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
