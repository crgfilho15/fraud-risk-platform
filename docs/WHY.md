# Why this project

Fintech and payments companies in Portugal and remote Europe hire junior ML, data and backend engineers, and fraud and risk is a core problem for them. Postings for these roles repeat the same requirements. Each one maps to a part of this repo:

| Typical requirement | Where it is covered |
|---|---|
| Python, clean and tested code | whole package, pytest, ruff |
| SQL, data modeling, window functions | phase 1, `sql/` |
| ML on imbalanced data, evaluation | phase 1, `models/` |
| Experiment tracking, model registry | MLflow, phase 1 |
| REST APIs, serving a model | FastAPI, phase 2 |
| Docker, docker compose | phase 2 |
| CI/CD | GitHub Actions, phase 0 onward |
| Orchestration (Airflow) | phase 3 |
| Monitoring, drift | Evidently, phase 3 |
| Cloud (AWS), infrastructure as code | phase 4 |
| LLMs, RAG, agents, evaluation | phase 5 |
| Spark (often listed) | optional comparison in phase 6 |

Limit: the data is synthetic. The goal is to show engineering practice and judgment, not a real fraud result. The README says this plainly.
