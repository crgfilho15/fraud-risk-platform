---
name: session-end
description: Close a work session: update progress, write the learning note, commit. Use when stopping for the day.
disable-model-invocation: true
allowed-tools: Read Edit Write Bash(git status) Bash(git add *) Bash(git commit *) Bash(python -m pytest *) Bash(ruff check *)
---
1. Run tests and `ruff check .`; fix or record failures.
2. Update `docs/PROGRESS.md`: date, done today, what runs now with commands, exact next step, known issues.
3. Write or update the learn note for what was built today (`docs/learn/_TEMPLATE.md`) and add its 3 best questions to `docs/INTERVIEW_BANK.md`.
4. Commit with a clear message. Do not push.
5. Reply in Portuguese in 5 lines: what was done, what to review before the next session, the next step.
