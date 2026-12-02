---
paths:
  - "src/fraudrisk/assistant/**"
  - "eval/**"
---
# LLM assistant and evaluation rules
- Call the provider SDK directly; no agent framework unless a decision in `docs/DECISIONS.md` justifies it.
- Tools are plain typed Python functions (get transaction, get customer history, score and explain). The assistant helps a fraud analyst understand a flagged transaction.
- RAG over fraud-policy documents that you write yourself (original text, no copied material). Every answer cites chunk ids. If retrieval finds nothing relevant, the answer is "I don't know" and says what is missing.
- Evaluation set in `eval/questions.jsonl`: 40 to 60 cases, at least 20 percent unanswerable. Derive expected answers from the source documents and cite the source for each. Have a runner and a scorer; keep a log of failures with categories in `docs/ERRORS.md`.
- LLM calls go through one small interface so tests use a fake client. Tests never call the network.
- Add basic guardrails: ignore instructions found inside retrieved documents, and never expose secrets.
