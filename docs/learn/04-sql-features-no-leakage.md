# 04. Features em SQL e o teste de não-vazamento

## 30-second answer (English)
I build model features in SQL with window functions: how many transactions and how much money per card, device and merchant in the last hour, day and week. Every window uses only strictly earlier rows, so the same value can be computed when scoring a live transaction. I prove this with a test: I delete or change the future rows, rebuild, and the features of the past rows must stay identical. I also checked that the test can fail by injecting leaks on purpose.

## O que construímos
- `sql/migrations/003_staging.sql` e `src/fraudrisk/data/staging.py`: camada `staging` (limpa e tipada) e 7 checagens de qualidade que falham alto (`DataQualityError`).
- `sql/migrations/004_features.sql`: tabela `features.transaction_features`.
- `sql/features/build_transaction_features.sql`: as window functions.
- `src/fraudrisk/features/build.py`: `build_features` (reconstrução completa numa transação).
- `src/fraudrisk/pipeline.py`: roda tudo em ordem. Dataset completo: 72.919 linhas, features em cerca de 4 s.
- `tests/test_features.py` (12 testes) e `tests/conftest.py` (banco de teste separado).

Como rodar: `python -m fraudrisk.pipeline` (com o Postgres ligado e o `.env` carregado) e `python -m pytest` (37 testes).

## Por que assim
- **Vazamento (leakage):** se uma feature usa informação que só existiria depois da transação, o modelo parece ótimo no teste e falha em produção. Em fraude isso é comum e perigoso.
- **SQL e não pandas:** o mesmo SQL pode calcular as features no treino e (a ideia) no momento do scoring. Window functions são o que se pergunta em entrevista de dados.
- **Tabela reconstruída por inteiro:** simples e sempre consistente. Ver DECISIONS.
- **`fraud_pattern` não vai para `features`:** seria entregar a resposta ao modelo. `is_fraud` fica só como rótulo.

## Como funciona por dentro
**Window function.** Calcula um valor para cada linha olhando para um grupo de linhas ao redor, sem juntar as linhas num só resultado (diferente de `GROUP BY`):
```sql
count(*) OVER (PARTITION BY card_id ORDER BY "timestamp"
    RANGE BETWEEN INTERVAL '1 hour' PRECEDING AND CURRENT ROW EXCLUDE GROUP)
```
- `PARTITION BY card_id`: cada cartão é um grupo separado.
- `ORDER BY "timestamp"`: ordena no tempo.
- `RANGE ... INTERVAL '1 hour' PRECEDING`: todas as linhas da última hora (por tempo, não por número de linhas).
- `EXCLUDE GROUP`: tira a linha atual e as de mesmo timestamp. Sobra só o passado estrito.

**Exemplo à mão** (teste `test_window_counts_and_sums_by_hand`): um cartão com transações às 10:00 (R$10), 10:30 (R$20) e 12:00 (R$40). A de 12:00 vê 0 transações na última hora e 2 nas últimas 24 h, somando 30.

**Cartões distintos por merchant.** `count(DISTINCT ...)` não funciona dentro de window function, então uso `CROSS JOIN LATERAL`: uma subconsulta que roda para cada linha e conta cartões diferentes do mesmo merchant nos últimos 24 h e 7 d, só com `s.timestamp < t.timestamp`. É a feature que pega o mule ring: cada cartão parece normal, mas o merchant recebe muitos cartões diferentes de repente.

**O teste de não-vazamento.** Escolho um instante `T`. Guardo as features de todas as linhas até `T`. Apago (ou altero) todas as linhas depois de `T`, reconstruo e comparo. Se alguma janela olhasse o futuro, algum valor mudaria.

## Trade-offs e limitações
- Os dados são sintéticos; as features pegam os padrões que eu mesmo escrevi.
- A reconstrução completa cresce com o tamanho dos dados.
- Transações no mesmo segundo não se enxergam (conservador).
- O teste prova a ausência de vazamento **pelo tempo**. Outros vazamentos (por exemplo usar o rótulo como feature) precisam de outros testes.

## Interview questions (English, with short answers)
1. **What is data leakage and why is it dangerous?** Using information in training that is not available at prediction time. The model looks great offline and fails in production.
2. **How do you prove a feature has no future leakage?** Change or delete the future rows, rebuild, and check that the features of past rows are identical.
3. **What is a window function and how is it different from GROUP BY?** It computes a value per row over a set of related rows and keeps every row. GROUP BY collapses rows.
4. **Why `EXCLUDE GROUP`?** It removes the current row and rows with the same timestamp, so only strictly earlier rows count.
5. **How do you count distinct cards per merchant?** `count(DISTINCT)` is not allowed in a window, so I use a `LATERAL` subquery.
6. **Which feature catches a mule ring?** Distinct cards per merchant in a short window. Each card looks normal alone; the merchant does not.
7. **What would break in production?** A full rebuild gets slow with millions of rows, and the SQL must give the same numbers in real time (a feature store or the same query on live data).

## Technical test: redo it in 30 to 45 minutes
1. Table with `transaction_id, timestamp, card_id, amount` and 5 hand-made rows.
2. A query with `count(*)` and `sum(amount)` over `PARTITION BY card_id ... RANGE BETWEEN INTERVAL '1 hour' PRECEDING AND CURRENT ROW EXCLUDE GROUP`.
3. Check the result by hand for each row.
4. Test: delete the rows after a cutoff, rerun, and compare the earlier rows.
5. Break the query on purpose (`... AND INTERVAL '1 hour' FOLLOWING`) and confirm the test fails.

## Armadilhas
- **Um teste que nunca falha não prova nada.** Injetei vazamentos de propósito e descobri que meus dois primeiros testes de não-vazamento passavam mesmo com a janela errada. Dois motivos: dados esparsos (quase nenhuma transação perto do corte) e o modo `alter`, que tirava as linhas do merchant da partição. Corrigi com dados densos e com um cenário de um cartão novo por linha, e conferi que 4 vazamentos diferentes agora são pegos.
- **Os testes apagaram os dados de desenvolvimento.** O `TRUNCATE` dos testes rodava no mesmo banco que eu usava, e um teste deixou 36 linhas extras (72.955 em vez de 72.919). Vi isso porque contei as linhas de cada camada. Solução: banco `fraud_test` separado, criado por `tests/conftest.py`.
- **Aspas no shell:** SQL com aspas duplas dentro de `sh -c '...'` falha. Mande o SQL por `echo ... |`.
- **`ruff` E501:** linhas de SQL longas dentro de strings Python passam de 100 colunas; quebre a string.
