# 02. Gerador de dados sintéticos

## 30-second answer (English)
I wrote a data generator with a fixed seed, so the same seed always gives the same transactions. It creates normal customer behavior and then injects four fraud patterns that I wrote by hand: card testing, account takeover, mule rings and unusual place or amount. Tests prove that the data is repeatable, that the fraud rate is close to 1.5%, and that each pattern has the signature I documented. The data is synthetic, so the results will show engineering practice, not real fraud performance.

## O que construímos
- `src/fraudrisk/data/generator.py`: cria o "mundo" (clientes, cartões, dispositivos, comerciantes), gera transações normais e injeta fraude. A função principal é `generate(config)`.
- `src/fraudrisk/data/patterns.py`: uma função por padrão de fraude (`card_testing`, `account_takeover`, `mule_ring`, `unusual_geo_amount`) e o dicionário `PATTERNS` com a parcela de cada um.
- `tests/test_generator.py`: 15 testes.
- `docs/FRAUD_PATTERNS.md`: descreve cada padrão e o limite honesto do dado sintético.

Como rodar:
```
python -c "from fraudrisk.data.generator import generate; print(generate().head())"
python -m pytest tests/test_generator.py
```
Resultado padrão: 72.919 transações, 1,53% de fraude, 2.000 clientes, 90 dias.

## Por que assim
- **Gerador próprio (numpy e pandas)** em vez de Faker ou SDV: assim eu controlo cada padrão de fraude e você consegue explicar exatamente o que o modelo vai aprender. Faker gera dados "bonitos", mas sem comportamento.
- **Seed fixa**: sem isso, cada execução daria dados diferentes e nenhum resultado seria reproduzível. Reprodutibilidade é requisito de ML sério.
- **Um padrão por função**: cada história de fraude fica isolada e testável.
- **A `fraud_pattern` existe só para análise**: se virasse feature do modelo, ele "colaria" no gabarito (vazamento de rótulo).

## Como funciona por dentro
- **`np.random.default_rng(seed)`**: cria um gerador de números aleatórios. Com a mesma seed, a sequência de números é idêntica. Todo o sorteio passa por esse único objeto `rng`.
- **Mundo fixo primeiro, transações depois**: cada cliente tem um valor típico (log-normal), um país de origem, 2 dispositivos e 5 comerciantes favoritos. As compras normais usam esse perfil, então "fora do perfil" tem significado.
- **Poisson**: o número de compras por cliente segue uma distribuição de Poisson, boa para contagem de eventos raros em um período.
- **Log-normal**: valores de compra são sempre positivos e têm cauda longa (poucas compras grandes), como no mundo real.
- **Orçamento de fraude**: `target = fraud_rate * n_legit`. Cada padrão recebe uma fatia e o gerador cria incidentes até atingir a fatia. Por isso a taxa fica perto de 1,5%, não exatamente.
- **Os quatro padrões**:
  1. *card testing*: rajada de valores minúsculos num cartão em até 10 min.
  2. *account takeover*: poucas compras grandes em 1 hora, dispositivo e país novos.
  3. *mule ring*: vários cartões pagando os mesmos 1 ou 2 comerciantes. Cada cartão sozinho parece normal. O sinal está no **comerciante**, então precisaremos de features por comerciante.
  4. *unusual_geo_amount*: uma compra no exterior com valor 10 a 25 vezes o normal.

Exemplo da ideia da seed:
```python
import numpy as np

a = np.random.default_rng(42).integers(0, 100, 3)
b = np.random.default_rng(42).integers(0, 100, 3)
assert (a == b).all()  # mesma seed, mesmos números
```

## Trade-offs e limitações
- **Padrões inventados por nós**: o modelo vai aprender o que nós plantamos. O PR-AUC provavelmente será alto demais comparado a fraude real. Vamos dizer isso no README.
- Os horários são uniformes: não há ciclo diário ou semanal, e fraude real tem.
- Cada cliente tem 1 cartão e 2 dispositivos: simplificação.
- Sem conflito entre fraudes: dois incidentes podem cair no mesmo cartão e no mesmo momento.
- Fraude real tem **atraso de rótulo** (você só descobre semanas depois). Aqui o rótulo é instantâneo.
- Produção: os dados viriam de eventos reais de um sistema de pagamentos, não de um script.

## Interview questions (English, with short answers)
1. **Why use a fixed seed?**
   So results are reproducible. The same seed gives the same data, so tests and experiments can be compared.
2. **Why generate synthetic data instead of downloading a public dataset?**
   I control the fraud patterns, so I can explain what the model learns. Also, public fraud data is limited and hard to link to SQL features.
3. **What is the main limit of this data?**
   I invented the patterns, so a model can learn my own rules. Scores do not transfer to real fraud.
4. **Why is the fraud rate about 1.5% and not 50%?**
   Real fraud is rare. This forces us to use the right metrics (PR-AUC, recall at fixed precision) and not accuracy.
5. **Why must `fraud_pattern` not be a model feature?**
   It is derived from the label. The model would learn the answer directly: label leakage.
6. **In the mule ring pattern, each card looks normal. How can a model catch it?**
   With merchant-level features, such as how many different cards paid this merchant in the last days.
7. **What would break in production?**
   Real data has labels that arrive late, daily cycles and patterns that change. Our model would also need monitoring for drift.

## Technical test: redo it in 30 to 45 minutes
1. `pip install numpy pandas pytest`.
2. Create `rng = np.random.default_rng(seed)` and use only `rng` for all random choices.
3. Build a customers table: id, home country, typical amount (`rng.lognormal`).
4. Generate normal transactions: Poisson count per customer, timestamps uniform, amounts log-normal around the customer's typical amount.
5. Write one fraud function, for example card testing: pick a card, 5 to 15 transactions inside 10 minutes, amounts under 5. Mark `is_fraud=True`.
6. Concatenate, sort by `timestamp`, create `transaction_id`.
7. Write three tests: same seed gives equal frames (`pd.testing.assert_frame_equal`), fraud rate is in a range, the pattern's signature holds (for example every amount is at most 5).

## Armadilhas
- Usar `random` ou `np.random.rand` global em vez de um único `rng`: quebra a reprodutibilidade.
- Esquecer `kind="stable"` ao ordenar: empates de timestamp podem sair em ordem diferente.
- Deixar `fraud_pattern` entrar no modelo (vazamento de rótulo).
- Gerar a taxa de fraude em cima do total errado: aqui o alvo é sobre as transações legítimas, então a taxa final fica um pouco maior que o alvo.
- **`.gitignore` com regra larga demais** (erro real daqui): a linha `data/` ignorava qualquer pasta chamada `data`, inclusive `src/fraudrisk/data/`. O gerador não subiu para o GitHub e o CI falhou, enquanto na minha máquina tudo passava. Correção: `/data/` (a barra inicial limita à raiz). Depois de cada commit, confira com `git ls-files` quais arquivos entraram; `git status` limpo não prova isso. Diagnóstico rápido: `git check-ignore -v <arquivo>` mostra qual regra ignora o arquivo.
- O ruff também respeita o `.gitignore`: arquivos ignorados nunca são verificados, então "ruff passou" pode enganar.
- Aqui, o `numpy 2.5` exigiu Python 3.12 no CI: o mínimo do projeto subiu de 3.11 para 3.12 (ver `docs/DECISIONS.md`).
