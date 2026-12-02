# Interview bank
Best questions from each learn note, with a short English answer. Updated by Claude at each session end.

## 01. Repo, packaging, CI
- **Why use a `src/` layout?** Tests import the installed package, not the local folder. This catches packaging mistakes early.
- **Why run tests in CI if they pass on your laptop?** CI starts from a clean machine. It finds hidden dependencies on my local setup.
- **What would break in production with this setup?** Dependencies are not pinned. I would add a lock file or a pinned Docker image.

## Weak spots
(filled by /interview-drill)
