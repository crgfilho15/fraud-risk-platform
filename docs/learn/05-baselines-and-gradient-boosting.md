# 05. Baselines, divisão temporal e gradient boosting

## 30-second answer (English)
I split the data by time: train on the oldest 50 days, choose the model and the threshold on the next 20 days, and look at the last 20 days only once. I compare a hand-written rule, logistic regression and gradient boosting. Fraud is rare, so I use PR-AUC and recall at a fixed precision, not accuracy. Gradient boosting wins, but the data is synthetic, so the score shows that the model learned my own patterns, not real fraud.

## O que construímos
- `src/fraudrisk/models/dataset.py`: lê a tabela de features, lista explícita de entradas (`FEATURES`) e `temporal_split` (treino, validação, teste).
- `src/fraudrisk/models/metrics.py`: `pr_auc`, `recall_at_precision`, `threshold_by_cost`, `total_cost` (funções puras).
- `src/fraudrisk/models/estimators.py`: `rule_score`, `logistic_regression()`, `gradient_boosting()`.
- `src/fraudrisk/models/train.py`: o experimento completo. Rode: `python -m fraudrisk.models.train`.
- Testes: `tests/test_dataset.py`, `tests/test_metrics.py`, `tests/test_models.py` (66 testes no total no repo).

## Por que assim
- **Divisão por data, nunca aleatória.** Na vida real o modelo é treinado no passado e pontua o futuro. Embaralhar colocaria transações futuras no treino e daria uma nota inflada.
- **Três partes.** Treino ajusta o modelo. Validação escolhe o modelo e o limiar. Teste é olhado **uma vez**. Se eu ajustasse algo olhando o teste, ele deixaria de ser um teste.
- **Baselines primeiro.** Sem uma régua simples, "0,97" não significa nada. O gradient boosting só fica se vencer a regra e a regressão logística.
- **Sem acurácia.** Com 1,8% de fraude, um modelo que diz "nunca é fraude" tem 98,2% de acurácia e não pega nada.

## Como funciona por dentro
**PR-AUC.** A curva precisão-recall mostra, para cada limiar, quantas das fraudes pegamos (recall) e quantos dos alertas eram fraude de verdade (precisão). A área sob a curva resume tudo num número. Um modelo cego tem PR-AUC igual à taxa de fraude (cerca de 0,018), então 0,97 é muito acima disso.

**Recall com precisão fixa.** "Se eu exijo que 80% dos alertas sejam fraude, que fatia das fraudes eu pego?" É a pergunta de negócio: analistas só conseguem revisar um número limitado de alertas.

**Limiar por custo.** Uma fraude perdida custa mais que um alarme falso. Com custo 10 contra 1, o `threshold_by_cost` testa cada corte possível e escolhe o de menor custo total. Escolho na validação e **aplico o mesmo limiar** no teste.

**Exemplo à mão** (`tests/test_metrics.py`): scores 0,9 (fraude), 0,8 (ok), 0,7 (fraude), 0,2 e 0,1 (ok). Cortando em 0,7 pegamos as 2 fraudes com 1 alarme falso: custo = 1 alarme falso x 1 = 1.

**Pipeline do scikit-learn.** Junta o pré-processamento e o modelo num só objeto. Os mesmos passos rodam no treino e na hora de pontuar, e nada é esquecido. A regressão logística precisa de `log1p` (para domar caudas longas), imputação e escala; as árvores do gradient boosting não precisam.

**`class_weight="balanced"`.** Dá mais peso às fraudes na função de perda, para o modelo não ignorar a classe rara.

## Resultados (dados sintéticos)
PR-AUC: regra 0,635, regressão logística 0,818, gradient boosting 0,970 no teste (validação: 0,684, 0,879, 0,973; os valores do gradient boosting mudaram na terceira casa no bloco 5, veja a nota 06). Recall com precisão 0,8 no teste: 0,483 (regra), 0,679 (logística) e 0,953 (gradient boosting).

## Trade-offs e limitações
- **O número é alto porque os padrões são meus.** Os modelos aprendem as regras que eu escrevi. Não diz nada sobre fraude real.
- **A regra à mão é mais forte que uma regra real,** porque eu a escrevi conhecendo o gerador.
- **Taxa de fraude diferente por parte** (1,30%; 1,81%; 1,81%): as fraudes vêm em rajadas, com semanas de 0,6% a 2,7%. Não investiguei mais a fundo.
- **Custo 10 para 1 é uma suposição,** não um dado. Os custos estão em unidades inventadas.
- **Sem ajuste de hiperparâmetros** e sem calibração ainda (bloco 5).

## Interview questions (English, with short answers)
1. **Why split by time and not randomly?** The model is trained on the past and scores the future. A random split leaks future information into training and inflates the score.
2. **Why three sets?** Train fits the model, validation picks the model and threshold, test is read once for an honest number.
3. **Why not accuracy?** With 1.8 percent fraud, "never fraud" is 98 percent accurate and useless. I use PR-AUC and recall at a fixed precision.
4. **What does PR-AUC of 0.97 mean here, and what does it not mean?** The model ranks frauds above normal rows very well on this data. It does not mean 0.97 on real fraud: I wrote the patterns myself.
5. **How do you choose the threshold?** With costs: a missed fraud costs more than a false alarm. I choose the cut with the lowest total cost on validation, then apply it unchanged to test.
6. **Why compare with a baseline?** A number alone means nothing. The complex model must beat a rule and a logistic regression to justify its cost.
7. **How do you handle imbalance?** Class weights first. It is simple and has no side effects on the data. Oversampling comes only if it is justified.

## Technical test: redo it in 30 to 45 minutes
1. Load a table with a timestamp, a few numeric columns and a 0/1 label.
2. Split by two dates into train, validation and test. Check that no row is lost and the order is kept.
3. Fit logistic regression with `class_weight="balanced"` on train.
4. Compute PR-AUC on validation with `average_precision_score`. Compare with the fraud rate.
5. Choose a threshold on validation for a fixed precision. Apply it to test.
6. Add a gradient boosting model and compare.

## Armadilhas
- **Divisão aleatória** é o erro clássico e deixa o resultado bonito demais.
- **Escolher o limiar no teste** invalida o teste. Aqui o limiar vem da validação.
- **Ordem das colunas e tipos:** `NUMERIC` do Postgres chega como `Decimal` no pandas; converta para `float`.
- **Categorias novas na hora de pontuar:** o `OneHotEncoder` usa `handle_unknown="ignore"` e o `OrdinalEncoder` usa `unknown_value=nan`, senão o modelo quebra com um país nunca visto.
- **Lista de colunas por exclusão** é perigosa: uma coluna nova vira feature sem ninguém perceber. Usamos lista explícita.
