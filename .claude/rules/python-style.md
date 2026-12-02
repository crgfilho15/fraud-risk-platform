---
paths:
  - "**/*.py"
---
# Python style
- Python 3.11+, type hints on public functions, short docstring saying what and why when the name is not enough.
- ruff enforces style (config in `pyproject.toml`); do not hand-format.
- Small pure functions; keep I/O (database, network, files) at the edges so logic is testable.
- Fix random seeds and log them. Use `logging`, never `print`, in library code.
- Config comes from environment variables read in one place (`src/fraudrisk/config.py`), never hard-coded.
