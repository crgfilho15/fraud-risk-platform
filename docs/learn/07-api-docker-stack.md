# 07. API de scoring e stack em Docker

## 30-second answer (English)
I serve the fraud model through a FastAPI service. `/score` receives the features of one transaction, checks them with Pydantic, and returns a calibrated probability, a flag, the top three SHAP reasons and the model version. The model is loaded once at startup from the MLflow registry. Docker Compose starts postgres, MLflow, a training job and the API from a clean clone, with pinned dependencies and a non-root image.

## O que construímos
- `src/fraudrisk/api/schemas.py`: o contrato (Pydantic). O que entra e o que sai.
- `src/fraudrisk/api/service.py`: a lógica (probabilidade + razões SHAP) e o carregamento do modelo.
- `src/fraudrisk/api/main.py`: o FastAPI com `/health` e `/score`.
- `tests/test_api.py`: 12 testes, sem MLflow e sem banco (modelo pequeno treinado no teste).
- `Dockerfile`, `docker-compose.yml`, `requirements.lock`, `.dockerignore`.
- Job `stack` no CI: sobe tudo e chama a API.
- Rodar: `cp .env.example .env` e `docker compose up --build`. Depois `curl localhost:8000/health`.

## Por que assim
1. **Features já calculadas no pedido** (e não a transação crua). Calcular janelas de 7 dias exige o histórico do cartão no banco a cada chamada. Em produção as features vêm de um lugar único (feature store ou o mesmo SQL do treino). Se treino e serving calculam diferente, o modelo erra sem avisar: isso se chama *training-serving skew*.
2. **Serviço separado da API.** `service.py` não conhece HTTP. Dá para testar sem servidor e a camada web fica fina.
3. **Modelo carregado uma vez** no startup (`lifespan`). Carregar a cada pedido custaria segundos.
4. **Carregar com skops e a nossa lista de tipos.** A MLflow lê a lista de tipos confiáveis do próprio arquivo do modelo. Um arquivo forjado poderia liberar qualquer coisa. Aqui a lista é uma constante no nosso código.
5. **Uma imagem, três comandos** (api, mlflow, trainer). Mesmo código e mesmas versões em todos.

## Como funciona por dentro
- **Pydantic** valida antes do seu código rodar. `amount: -1` ou país `XX` nunca chega ao modelo: a resposta é HTTP 422 com a mensagem do erro. `extra="forbid"` faz um campo com erro de digitação virar erro, e não ser ignorado.
- **Probabilidade calibrada e `flagged`.** `flagged = probabilidade >= limiar`, onde o limiar (0,073) foi escolhido na validação por custo (fraude perdida custa 10, alarme falso custa 1).
- **Razões SHAP.** Cada feature recebe uma contribuição em log-odds. Mostramos as 3 maiores que *aumentaram* o risco. Exemplo real: `amount` 950 (+12,1), `country` US (+1,9), `amount_vs_card_avg_7d` 8,0 (+1,6).
- **Docker, em uma frase:** a imagem é a receita fechada (Python + bibliotecas + código); o container é a imagem rodando. **Compose** liga vários containers e eles se acham pelo nome do serviço (`postgres`, `mlflow`).
- **Camadas e cache.** O `requirements.lock` é copiado e instalado antes do código. Mudou só o código? A camada pesada vem do cache.
- **`depends_on` com condição.** `trainer` espera postgres e mlflow ficarem *healthy*. `api` espera o `trainer` terminar com sucesso (`service_completed_successfully`). Sem isso a API subiria sem modelo.
- **Healthcheck:** o Docker chama `/health` a cada 5 s. Só então o container conta como saudável.
- **Usuário não-root:** se alguém invadir a API, ele é o usuário `app`, sem direitos no sistema.

## Trade-offs e limitações
- O modelo é treinado em dados **sintéticos**. A API mostra engenharia de serving, não desempenho real.
- A API confia em quem chama: não confere se as features batem com o histórico.
- Sem autenticação e sem limite de pedidos. Qualquer um na rede chama `/score`.
- Imagem de 1,33 GB (mlflow, shap, scikit-learn). Multi-stage removeria pouco.
- Cada `docker compose up` registra uma nova versão do modelo.
- Sem `git` na imagem: as runs do trainer ficam com `git_commit=unknown`.

## Interview questions (English, with short answers)
1. **Why does the API load the model at startup and not per request?** Loading takes seconds and the model does not change between requests. A `lifespan` handler loads it once and keeps it in `app.state`.
2. **What happens with invalid input?** Pydantic rejects it before our code runs: HTTP 422 with the reason. The model never sees it.
3. **What is training-serving skew?** Features computed one way in training and another way in production. The model then sees data it was not trained for. Fix: one shared feature definition.
4. **Why do you return reasons and not just a score?** An analyst must decide fast and a bank must justify a block. SHAP gives each feature's push on this one score.
5. **Why not `pickle` for the model?** Loading a pickle can run any code in the file. I use skops with an allow-list of types written in my own code.
6. **Why `depends_on` with `service_completed_successfully`?** The API needs a registered model. The training job must finish first, and if it fails the API must not start.
7. **What would break in production?** No auth or rate limit, features trusted from the caller, no monitoring of drift, one instance, model version changes on restart. Phase 3 and 4 address part of this.

## Technical test: redo it in 30 to 45 minutes
1. `pip install fastapi uvicorn pydantic` and a model saved to disk.
2. A Pydantic class with the features and constraints (`ge=0`, `Literal` for categories).
3. `@asynccontextmanager` lifespan that loads the model into `app.state`.
4. `GET /health` and `POST /score` (a normal `def`: the model call is CPU work).
5. Tests with `TestClient`: one valid case, one 422 case, one case where the fraud scores higher than the normal one.
6. Dockerfile: `python:3.12-slim`, copy the lock first, install, copy code, `USER app`, `CMD uvicorn ... --host 0.0.0.0`.
7. Compose with a healthcheck and `depends_on`.

## Armadilhas
- **O clone limpo achou o que o teste local não achou.** Um `sed` no Git Bash escreveu `\n` literal dentro do Dockerfile. Só `docker compose up --build` numa cópia nova mostrou o erro. Lição: teste de "funciona do zero" é um teste de verdade.
- **Slim não tem `git`.** `git_info()` só tratava "git retornou erro", não "git não existe". O trainer quebrou depois do treino. Agora há um teste.
- **Uma nota errada no PROGRESS.** Ela dizia que `load_model` aceita `skops_trusted_types`. Na MLflow 3.18 só o `log_model` aceita. Ao rodar com o modelo real vimos o `TypeError`. Lição: rode contra o artefato real, não só contra um modelo de brinquedo no teste.
- **`httpx2`.** O Starlette novo exige `httpx2` para o `TestClient`, não `httpx`.
- **Paths relativos ao `__file__`.** O código acha `sql/` a partir do próprio arquivo. Instalar o pacote normal o moveria para `site-packages` e quebraria. Por isso `pip install -e .` na imagem.
- **Exemplo de fraude "inventado" não foi marcado.** 6 transações em 1 h mas só 2 em 24 h é inconsistente. Com fraudes reais da tabela: 188 de 200 marcadas e 0 de 200 normais (dados sintéticos).
