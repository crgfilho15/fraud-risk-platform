# Interview bank
Best questions from each learn note, with a short English answer. Updated by Claude at each session end.

## 01. Repo, packaging, CI
- **Why use a `src/` layout?** Tests import the installed package, not the local folder. This catches packaging mistakes early.
- **Why run tests in CI if they pass on your laptop?** CI starts from a clean machine. It finds hidden dependencies on my local setup.
- **What would break in production with this setup?** Dependencies are not pinned. I would add a lock file or a pinned Docker image.

## 02. Synthetic data generator
- **Why use a fixed seed?** So results are reproducible. The same seed gives the same data, so tests and experiments can be compared.
- **What is the main limit of this data?** I invented the patterns, so a model can learn my own rules. Scores do not transfer to real fraud.
- **In the mule ring pattern, each card looks normal. How can a model catch it?** With merchant-level features, such as how many different cards paid this merchant in the last days.

## 03. Postgres and idempotent ingestion
- **What does idempotent mean, and how did you get it?** Running it twice gives the same result as once. Primary key on `transaction_id` plus `ON CONFLICT DO NOTHING`.
- **How do you test code that needs a database?** I use a real Postgres: Docker locally, a service container in CI. I do not mock it, because a mock would not catch SQL errors.
- **What would break in production?** Two loaders at the same time, very large files (I would use `COPY`), and migrations that cannot be re-run (I would add a history table).

## 04. SQL features and no-leakage test
- **How do you prove a feature has no future leakage?** Change or delete the future rows, rebuild, and check that the features of past rows are identical. I also injected leaks on purpose to check that the test can fail.
- **How is a window function different from GROUP BY?** It computes a value per row over related rows and keeps every row. GROUP BY collapses rows into one.
- **How do you catch a mule ring with features?** Count distinct cards per merchant in a short window. Each card looks normal alone; the merchant does not.

## 05. Baselines, temporal split and gradient boosting
- **Why split by time and not randomly?** The model is trained on the past and scores the future. A random split leaks future information into training and inflates the score.
- **Why not accuracy for fraud?** With 1.8 percent fraud, "never fraud" is 98 percent accurate and catches nothing. I use PR-AUC and recall at a fixed precision.
- **What does PR-AUC 0.97 mean on your data, and what does it not mean?** The model ranks fraud above normal rows very well here. It does not transfer to real fraud, because I wrote the patterns myself.

## 06. MLflow, calibration and SHAP
- **What is calibration and why does a fraud API need it?** It makes the score match real frequencies, so "0.4" means about 40 in 100. The cost threshold and the analysts depend on it.
- **Why fit the calibrator on validation?** Train rows are over-confident (the model saw them) and test is for reporting once.
- **How do you know a SHAP explanation is right?** Base value plus contributions must equal the model output. My test failed with native categorical splits (error of 22 log-odds), so I changed how the model reads categories.
- **Does calibration change PR-AUC?** Platt does not. Isotonic can create ties and lower it: 0.997 to 0.957 on small data.

## 07. API and Docker stack
- **Why does the API load the model once at startup?** Loading takes seconds and the model does not change per request. A FastAPI `lifespan` handler loads it into `app.state`.
- **What is training-serving skew?** Features computed differently in training and in production, so the model sees data it was not trained for. I avoid it by documenting that `/score` takes features from one shared definition, and I test that the schema equals the model's feature list.
- **Why not pickle?** Loading a pickle can run any code. MLflow reads the trusted types from the model file itself, so I load with skops and an allow-list written in my own code.

## Weak spots
(filled by /interview-drill)
