# Como começar (5 minutos)

1. Extraia esta pasta e entre nela (`fraud-risk-platform/`). Use WSL2 (Ubuntu) se puder.
2. `git init -b main`, crie um repo PUBLICO vazio no GitHub chamado `fraud-risk-platform` e ligue: `git remote add origin <url>`.
3. `cp .env.example .env` (so voce edita o .env; o Claude nao consegue le-lo).
4. Abra o terminal nesta pasta e rode `claude`. Aperte Shift+Tab ate o modo de planejamento.
5. Cole o prompt "First session" de `docs/PROMPTS.md`.
6. Quando ele terminar, rode `git push` voce mesmo (o Claude nao tem permissao de push).
7. Nas proximas vezes: abra `claude` e digite `/status`.
8. Apague este arquivo depois.
