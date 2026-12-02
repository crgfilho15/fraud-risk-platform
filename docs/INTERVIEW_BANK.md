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

## Weak spots
(filled by /interview-drill)
