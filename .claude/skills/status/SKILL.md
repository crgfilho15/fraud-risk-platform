---
name: status
description: Tell the owner exactly where the project stands and the next step. Use at the start of any session or whenever the owner feels lost.
disable-model-invocation: true
allowed-tools: Read Bash(git log *) Bash(git status) Bash(python -m pytest *)
---
1. Read `docs/PROGRESS.md`, the `Current phase` in `docs/ROADMAP.md`, and the latest note in `docs/learn/`.
2. Run `git log --oneline -10`, `git status` and the tests to confirm the real state matches PROGRESS.md; if not, say what differs.
3. Reply in Portuguese, under 15 lines: current phase, what works now (with the command to see it), what is not done, and the single next step with its first command.
4. Then start that next step unless the owner says otherwise.
