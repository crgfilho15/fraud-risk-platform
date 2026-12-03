# 03. Postgres e ingestão idempotente

## 30-second answer (English)
I run Postgres in Docker Compose and load the synthetic transactions into a `raw` schema. The loader is idempotent: the primary key is `transaction_id` and the insert uses `ON CONFLICT DO NOTHING`, so running it twice does not create duplicates. Migrations are numbered SQL files that I can re-run safely. The same tests run on my laptop and in CI against a real Postgres.

## O que construímos
- `docker-compose.yml`: um serviço `postgres:18` com volume `pgdata` e healthcheck. Valores vêm do `.env`.
- `sql/migrations/001_schemas.sql`: schemas `raw`, `staging`, `features`.
- `sql/migrations/002_raw_transactions.sql`: tabela `raw.transactions` (chave primária `transaction_id`, `CHECK (amount > 0)`, índice em `(card_id, timestamp)`).
- `src/fraudrisk/config.py`: lê `POSTGRES_*` do ambiente num só lugar; falha com mensagem clara se faltar algo.
- `src/fraudrisk/data/load.py`: `apply_migrations`, `to_rows`, `load_transactions`, `main`.
- `tests/test_load.py`: 5 testes (3 precisam do banco e são pulados sem ele).
- CI: bloco `services: postgres` com credenciais descartáveis.

Como rodar:
```
cp .env.example .env              # PowerShell: Copy-Item .env.example .env
docker compose up -d postgres
set -a; . ./.env; set +a          # bash; carrega as variáveis na sessão
python -m fraudrisk.data.load     # carrega 72.919 linhas
python -m pytest                  # 20 testes
```

## Por que assim
- **Camadas `raw` / `staging` / `features`:** `raw` guarda o dado como chegou e nunca é editado. Se um erro aparecer depois, você refaz `staging` e `features` a partir do `raw`.
- **SQL puro com psycopg, sem ORM:** o projeto vive de window functions; o ORM esconderia o SQL que precisamos explicar.
- **Loader aplica as migrações:** `docker-entrypoint-initdb.d` só roda quando o volume é criado e não existe no CI. Ver DECISIONS.
- **Credenciais só no `.env`:** o `.env` está no `.gitignore`; o repositório tem só o `.env.example`.

## Como funciona por dentro
**Idempotência.** Uma operação é idempotente se repeti-la dá o mesmo resultado que fazê-la uma vez. Sem isso, um job que falha no meio e roda de novo duplicaria dados. Aqui:
```sql
INSERT INTO raw.transactions (...) VALUES (...)
ON CONFLICT (transaction_id) DO NOTHING
```
Se o `transaction_id` já existe, a linha é ignorada. `cursor.rowcount` diz quantas linhas eram novas: 72.919 na primeira vez, 0 na segunda. É isso que o teste `test_load_twice_does_not_duplicate` verifica.

**Migração.** Um arquivo SQL numerado que muda o banco. `CREATE ... IF NOT EXISTS` permite rodar de novo sem erro.

**Healthcheck.** `pg_isready` diz se o Postgres aceita conexões. Sem ele, o teste poderia começar antes do banco estar pronto.

**NaN vs NULL.** O pandas guarda "sem valor" como `NaN`; o SQL precisa de `NULL`. `to_rows` converte `fraud_pattern` vazio em `None`, que o psycopg envia como `NULL`.

## Trade-offs e limitações
- `executemany` com 73 mil linhas é simples e rápido o bastante aqui. Para milhões de linhas, o `COPY` é bem mais rápido.
- Não há tabela de histórico de migrações. Se uma migração precisar rodar só uma vez, criamos `schema_migrations` antes.
- A senha do CI (`ci`) é descartável; o banco morre com o job. Não é um segredo real.
- Os dados continuam sintéticos.

## Interview questions (English, with short answers)
1. **What does idempotent mean, and how did you get it?** Running it twice gives the same result as once. Primary key on `transaction_id` plus `ON CONFLICT DO NOTHING`.
2. **Why `raw`, `staging` and `features` schemas?** Raw is never edited, so I can rebuild later layers from it. Each layer has one job.
3. **Why not an ORM?** The project is about SQL window functions. Plain SQL is explicit and I can explain every query.
4. **Why does the loader run the migrations?** `initdb.d` only runs on a new volume and does not exist in CI. One path for both.
5. **How do you test code that needs a database?** A real Postgres (Docker locally, a service container in CI). Tests skip if the variables are missing. I do not mock the database, because mocks would not catch SQL errors.
6. **What would break in production?** Two loaders at the same time, huge files (use `COPY`), and migrations that cannot be re-run (add a history table).
7. **Why is the CI password in the YAML file OK?** It protects a throwaway container that lives for one job. Real secrets go in GitHub Secrets.

## Technical test: redo it in 30 to 45 minutes
1. `docker-compose.yml` with `postgres`, env vars, a volume and a healthcheck.
2. A migration creating a table with a primary key.
3. A function that reads a DataFrame and inserts with `ON CONFLICT DO NOTHING`.
4. A test: load twice, `count(*)` equals the number of rows.
5. `docker compose up -d`, then `pytest`.

## Armadilhas
- **PowerShell não é bash.** O prefixo `!` do Claude Code roda em bash, então o comando PowerShell de carregar o `.env` falhou com erro de sintaxe. Em bash use `set -a; . ./.env; set +a`.
- **`days >= 14`** no gerador: o teste com `days=3` falharia na validação.
- **Postgres 18** mudou o caminho do volume para `/var/lib/postgresql`.
- **Regra de deny com curinga** (`.env.*`) bloqueou também o `.env.example`. Regras de deny não têm exceção.
- **Depois de cada commit**, conferir `git ls-files` (lição do incidente do `.gitignore`).
