# 01. Repo, packaging e CI

## 30-second answer (English)
I started the project with a Python package that anyone can install with one command. I added tests with pytest and a linter and formatter with ruff. A GitHub Actions workflow runs the same checks on every push, so a broken change cannot hide. This is the base for the other phases: the model, the API and the Docker image all reuse this setup.

## O que construímos
- `pyproject.toml`: define o pacote `fraudrisk` (nome, versão, Python >= 3.12; começou em 3.11 e subiu na fase 1), as dependências de desenvolvimento (`pytest`, `ruff`) e a configuração das duas ferramentas.
- `src/fraudrisk/__init__.py`: o pacote, com `__version__`.
- `tests/test_smoke.py`: um teste que só importa o pacote e confere a versão. Prova que a instalação funciona.
- `.github/workflows/ci.yml`: roda `ruff check`, `ruff format --check` e `pytest` em todo push e pull request.
- `Makefile`: atalhos (`make test`, `make lint`, `make fmt`). Cada um tem equivalente `python -m ...`, porque no Windows o `make` pode não existir.
- `.gitignore` e `.env.example`: o `.env` com segredos nunca vai para o git; só o exemplo vai.

Como rodar:
```
python -m venv .venv
.venv\Scripts\Activate.ps1      # Linux/WSL: source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
ruff check .
ruff format --check .
```

## Por que assim
- **Layout `src/`**: o código fica em `src/fraudrisk/`, não na raiz. Assim os testes só importam o pacote *instalado*, como um usuário real faria. Se o pacote estivesse quebrado, o teste falharia. Alternativa: código na raiz (mais simples, mas esconde erros de empacotamento).
- **setuptools**: é o padrão mais conhecido. Alternativas (poetry, uv, hatchling) são boas, mas exigem explicar mais uma ferramenta.
- **ruff no lugar de flake8 + black + isort**: uma ferramenta só, muito rápida, faz lint e formatação.
- **CI desde o dia 0**: é mais barato manter o CI verde desde o início do que consertar depois de 20 arquivos.
- **Versões das actions verificadas**: conferimos com `gh api` e usamos `checkout@v7` e `setup-python@v7` (as do kit eram v4 e v5).

Ver `docs/DECISIONS.md` para as alternativas e os trade-offs completos.

## Como funciona por dentro
- **`pip install -e .` (editable)**: não copia o código. Cria um link para a pasta `src/`. Você edita o arquivo e o efeito é imediato, sem reinstalar.
- **`.[dev]`**: instala o pacote e também o grupo opcional `dev` (`[project.optional-dependencies]`). Usuários finais não precisam de pytest.
- **Ambiente virtual (`.venv`)**: uma cópia isolada do Python e dos pacotes. Evita conflito entre projetos.
- **Regras do ruff** (`select = ["E", "F", "I", "B", "UP"]`): E = estilo pycodestyle, F = erros reais (variável não usada, import faltando), I = ordem dos imports, B = armadilhas comuns (bugbear), UP = sintaxe moderna do Python.
- **`ruff check` x `ruff format`**: o primeiro aponta problemas; o segundo reescreve o código num estilo único. Os dois são checados no CI.
- **CI**: uma máquina Linux limpa baixa o repo, instala e roda os checks. Se passa lá, não é "funciona na minha máquina".

Exemplo mínimo de teste, como o nosso:
```python
import fraudrisk


def test_package_imports():
    assert fraudrisk.__version__
```

## Trade-offs e limitações
- Sem arquivo de lock: as dependências têm só limite mínimo, então duas instalações em datas diferentes podem pegar versões diferentes. Em produção usaríamos lock ou imagem Docker com versões fixas (fase 2).
- CI só em uma versão do Python (hoje 3.12); a máquina local usa 3.14. Um bug exclusivo de 3.13 passaria.
- O teste atual é só de fumaça. Ele não valida nenhuma lógica de fraude, porque ainda não existe.
- As actions usam tag de versão maior (`@v7`) e não SHA do commit. É mais legível, porém menos seguro contra ataque de supply chain.
- O CI foi confirmado verde no GitHub após o primeiro push (run `46899543086`, 2026-12-02).

## Interview questions (English, with short answers)
1. **Why use a `src/` layout?**
   Tests import the installed package, not the local folder. This catches packaging mistakes early.
2. **What does `pip install -e ".[dev]"` do?**
   It installs the package in editable mode, so code changes apply at once, plus the optional dev tools like pytest and ruff.
3. **Why use a virtual environment?**
   It isolates the project's packages from other projects and from the system Python.
4. **What is the difference between `ruff check` and `ruff format`?**
   `check` finds problems like unused imports. `format` rewrites code to one style. CI checks both.
5. **Why run tests in CI if they pass on your laptop?**
   CI starts from a clean machine. It finds hidden dependencies on my local setup and gives the same check to every contributor.
6. **What would break in production with this setup?**
   Dependencies are not pinned, so a new release of a library could change behavior. I would add a lock file or a pinned Docker image.
7. **Why not pin GitHub Actions to a commit SHA?**
   Major tags are easier to read and update. SHA is safer against a compromised tag. I chose readability for now and would revisit it for a company repo.

## Technical test: redo it in 30 to 45 minutes
Starting from an empty folder:
1. `mkdir demo && cd demo && git init -b main`
2. `python -m venv .venv` and activate it.
3. Create `src/demo/__init__.py` with `__version__ = "0.1.0"`.
4. Create `pyproject.toml` with: setuptools build system, `[project]` (name, version, `requires-python = ">=3.11"`), `[project.optional-dependencies] dev = ["pytest", "ruff"]`, `[tool.setuptools.packages.find] where = ["src"]`, `[tool.ruff]` with `line-length = 100`, `[tool.pytest.ini_options] testpaths = ["tests"]`.
5. Create `tests/test_smoke.py` that imports `demo` and asserts the version.
6. `pip install -e ".[dev]"`, then `python -m pytest`, `ruff check .`, `ruff format .`.
7. Create `.github/workflows/ci.yml` with `actions/checkout`, `actions/setup-python`, `pip install -e ".[dev]"`, ruff and pytest. Push and see it green.
8. Add `.gitignore` (`.venv/`, `__pycache__/`, `.env`).

## Armadilhas
- Esquecer o `.[dev]` e depois ver "pytest: command not found".
- Rodar `pytest` fora do `.venv` (usa outro Python). Prefira `python -m pytest`.
- `ruff format` altera arquivos; `ruff format --check` só verifica. O CI usa o segundo.
- Commitar o `.env` por engano. O `.gitignore` protege, mas confira com `git status` antes de cada commit.
- Aqui, as versões das actions no kit eram antigas; conferimos e atualizamos em vez de confiar na memória.
- No Windows, `make` pode não existir. Use os comandos `python -m ...`.
