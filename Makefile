.PHONY: test lint fmt up down lock
test:
	python -m pytest
lint:
	ruff check .
fmt:
	ruff format .
# Whole stack (needs a .env copied from .env.example). Python equivalent: none, it is Docker.
up:
	docker compose up --build
down:
	docker compose down
# Regenerate requirements.lock on Linux + Python 3.12, the same as the image (not on Windows).
lock:
	docker run --rm -v "$(CURDIR):/work" -w /work python:3.12-slim sh -c \
	  "pip install -q pip-tools && pip-compile -q --strip-extras --no-header --output-file requirements.lock pyproject.toml"
