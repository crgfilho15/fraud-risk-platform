---
paths:
  - "src/fraudrisk/api/**"
  - "tests/test_api*"
  - "Dockerfile"
  - "docker-compose*.yml"
---
# API and container rules
- FastAPI with Pydantic models. Endpoints: `GET /health`, `POST /score` (returns probability, decision, top reasons, model version), later `POST /explain`.
- Invalid input returns 422 with a clear message, never 500. Load the model once at startup.
- Tests use `TestClient`, include an invalid-input case and a latency sanity check.
- Docker: slim base image, pinned dependencies, non-root user, no secrets in the image, healthcheck, multi-stage build when it reduces size.
