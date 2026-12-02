---
name: interview-drill
description: Quiz the owner like an interviewer on a topic from the project, then give feedback. Use before interviews or technical tests.
argument-hint: "[topic, default: everything built so far]"
disable-model-invocation: true
---
Topic: $ARGUMENTS.
Draw questions from `docs/INTERVIEW_BANK.md` and the code actually built. Ask one question at a time, in English, as a real interviewer would, mixing conceptual, "why did you choose" and "what would break in production" questions. After each answer give short feedback in Portuguese: what was right, what was missing, a better 2-sentence answer in simple English. After 8 questions summarize weak spots and add them to `docs/INTERVIEW_BANK.md` under "Weak spots". This skill is the only place where asking the owner questions is expected.
