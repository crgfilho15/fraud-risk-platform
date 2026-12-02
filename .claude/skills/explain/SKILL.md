---
name: explain
description: Explain a part of the project so the owner can defend it in an interview, and save it as a learn note. Use when the owner asks "me explica X" or wants to understand something already built.
argument-hint: "[topic or file]"
disable-model-invocation: true
---
Topic: $ARGUMENTS.
Read the relevant code first. Explain it in Portuguese from first principles, pointing to real files and functions. Then write `docs/learn/NN-topic.md` from the template, including a 30-second English answer, at least 5 interview questions with short answers, and the "redo it in a technical test" steps. If the code is hard to explain, say so and propose a simplification instead of explaining around it.
