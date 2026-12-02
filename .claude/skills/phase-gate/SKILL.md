---
name: phase-gate
description: Check whether the current phase gate is met, and unlock the CV line only if it is. Use when finishing a phase.
disable-model-invocation: false
allowed-tools: Read Bash(git log *) Bash(git status) Bash(python -m pytest *) Bash(ruff check *) Bash(docker compose *)
---
1. Read the gate checklist of the current phase in `docs/ROADMAP.md`.
2. Verify each item by running or reading, never by assumption. Tables: item, met / not met, evidence.
3. Run the `reviewer` subagent on the diff since the last phase.
4. If all met: tick the boxes, advance `Current phase`, write the honest CV and LinkedIn line this phase unlocks in `docs/PROGRESS.md`, and commit. If not: list the smallest next step.
