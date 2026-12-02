---
paths:
  - "pipelines/**"
  - "infra/**"
  - ".github/**"
---
# Orchestration, CI and cloud rules
- CI runs ruff and pytest on every push and must stay green. Pin action versions after checking current ones.
- Airflow DAG files hold only orchestration; business logic is imported from `src/fraudrisk`. Tasks are idempotent and have retries.
- Retraining DAG promotes a new model only if it beats the current one on the validation window; log the decision.
- Terraform is minimal (ECR, one compute target, S3, IAM with least privilege). Write it and a runbook, but never run `apply` or `destroy`: the owner runs them. Document cost, free-tier limits and the teardown command in `infra/README.md`.
