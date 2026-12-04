# One image for the whole stack: the api, the mlflow server and the training job use the same
# code and the same pinned libraries; compose picks a different command for each.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MLFLOW_DISABLE_AGENT_HINT=1 \
    GIT_PYTHON_REFRESH=quiet

WORKDIR /app

# Layer 1: the pinned libraries. Docker caches this layer, so it is rebuilt only when
# requirements.lock changes, not on every code edit.
COPY requirements.lock .
RUN pip install -r requirements.lock

# Layer 2: our code. --no-deps because every dependency is already installed from the lock.
# Editable (-e) on purpose: the code finds the sql/ folder relative to its own file
# (src/fraudrisk/.. -> /app/sql), so the code must stay in /app/src and not move to site-packages.
COPY pyproject.toml README.md ./
COPY src ./src
COPY sql ./sql
RUN pip install --no-deps -e .

# Do not run as root: if the app is compromised, the attacker is a user with no rights.
RUN useradd --create-home --uid 10001 app && mkdir /mlflow && chown app /mlflow
USER app

EXPOSE 8000
# Meant for the api (the default command). Compose overrides it per service.
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "fraudrisk.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
