# 06. MLflow, calibração e SHAP

## 30-second answer (English)
Every training run is logged in MLflow with its parameters, metrics, data dates and git commit, and the chosen model is registered. The raw scores of a class-weighted model are not probabilities, so I calibrate them on the validation set and report the effect on test once. SHAP gives the top reasons for each transaction, and I test that the reasons add up to the model score. That test caught a real bug: with native categorical splits, SHAP was wrong, so I changed how the model reads categories.

## O que construímos
- `models/calibration.py`: Platt e isotônica, `choose_method`, Brier, tabela de confiabilidade, `CalibratedScorer` (modelo + calibrador em um objeto só).
- `models/explain.py`: valores SHAP, os 3 motivos principais por transação e a importância global.
- `models/experiment.py`: o experimento completo (treina, escolhe, calibra, explica). Roda com `python -m fraudrisk.models.experiment`.
- `models/tracking.py`: registra tudo no MLflow e registra o modelo.
- Para ver os runs: `mlflow ui --backend-store-uri sqlite:///mlflow.db` e abrir http://localhost:5000.

## Por que assim
- **MLflow** é o caderno de laboratório: sem ele ninguém sabe qual código e quais dados geraram um modelo. Guarda parâmetros, métricas, datas, commit e o arquivo do modelo.
- **Calibração**: `class_weight="balanced"` trata fraude como se fosse tão comum quanto transação normal, então o score exagera o risco. Se a API diz 0,40 isso deve significar "cerca de 40 em 100 casos assim são fraude". O calibrador é um segundo modelo pequeno, ajustado **só na validação**. No treino o modelo já viu as linhas e é confiante demais; no teste é para reportar.
- **SHAP**: parte o score em contribuições por feature. Regra de ouro: `base + soma das contribuições = saída do modelo`. Se não soma, a explicação está errada.

## Como funciona por dentro
1. **Brier score** é o erro quadrado médio entre probabilidade e resultado (0 ou 1). Menor é melhor. Referência: dizer sempre a taxa de fraude dá 0,0178 aqui; nosso modelo calibrado dá 0,0024.
2. **Curva de confiabilidade**: agrupo as previsões em faixas e comparo a média prevista com a fração real de fraude em cada faixa. Modelo calibrado: as duas batem. Como fraude é rara, as faixas são finas embaixo (0 a 1%, 1 a 2%) e largas em cima.
3. **Platt** ajusta uma sigmoide (duas constantes) sobre o logit do score. **Isotônica** ajusta uma escada que só sobe. Isotônica é mais flexível, mas precisa de muitas fraudes e cria empates.
4. **Escolha do método**: ajusto cada um na primeira metade da validação e meço o Brier na segunda (a ordem do tempo se mantém).
5. **Limiar por custo, agora calibrado**: com probabilidades honestas, o limiar ótimo teórico é `custo_FP / (custo_FP + custo_FN) = 1/11 = 0,091`. O nosso saiu 0,073, perto. Isso é uma boa checagem de sanidade.
6. **SHAP em log-odds**: as contribuições explicam a margem bruta do modelo (antes do calibrador). Como o calibrador é monotônico, a ordem dos motivos continua valendo.

## Trade-offs e limitações
- Dados sintéticos: o modelo já saía quase calibrado porque separa muito bem os padrões que eu mesmo escrevi. Em dados reais a calibração costuma importar mais.
- As faixas do meio têm 10 a 30 linhas no teste: ruído. Não tire conclusões finas delas.
- Os 5 exemplos de motivos são todos das transações mais arriscadas (parecem *card testing*). Não verifiquei se o `mule_ring` e o `unusual_geo_amount` aparecem bem; a coluna `fraud_pattern` não entra nas features de propósito.
- O MLflow local em SQLite serve para um desenvolvedor. Em equipe, servidor com banco e armazenamento de objetos.
- Só carregue arquivos de modelo que o próprio projeto gerou (formato skops com tipos confiáveis listados).

## Interview questions (English, with short answers)
1. **What is calibration and why does a fraud API need it?** It makes the score match real frequencies. The API and the analysts read the number as a probability, and the cost threshold depends on it.
2. **Why fit the calibrator on validation and not on train or test?** The model is over-confident on train rows. Test is for reporting once. Validation is the held-out data we are allowed to learn from.
3. **Does calibration change the ranking?** A monotonic map does not, so PR-AUC stays the same. But isotonic creates ties, which can lower it. I saw 0.997 fall to 0.957 on small data.
4. **How do you know a SHAP explanation is right?** Base value plus contributions must equal the model output. My test failed by 22 log-odds with native categorical splits, so I changed the encoding.
5. **What do you log in MLflow and why?** Seed, params, data dates, git commit, metrics, plots and the model. To reproduce any result and trace any registered model to its code and data.
6. **What would break in production?** A local SQLite store with many users, calibration drifting as fraud changes (needs monitoring, phase 5), and explanations that are too slow (hence the exact tree explainer).

## Technical test: redo it in 30 to 45 minutes
1. Split the data by time. Fit a gradient boosting model on train.
2. Fit Platt on validation scores (`LogisticRegression` on the logit). Compare Brier on test before and after.
3. Build a reliability table with fine bins at the bottom.
4. `shap.TreeExplainer(model).shap_values(X)` and check that `values.sum(1) + expected_value` equals `model.decision_function(X)`.
5. `mlflow.set_tracking_uri("sqlite:///mlflow.db")`, `log_params`, `log_metrics`, `sklearn.log_model(..., registered_model_name=...)`.

## Armadilhas
- **SHAP que não soma**: acontece com divisões categóricas nativas. Sempre teste a aditividade.
- **Calibrar no teste** ou escolher o método olhando o teste: vaza informação.
- **Isotônica em poucos dados**: vira escada curta e perde ranking.
- **Nome de arquivo `inspect.py`** no scratchpad colidiu com o módulo `inspect` da biblioteca padrão e quebrou o import. Não dê a scripts nomes de módulos padrão.
- **MLflow 3.18 recusa tipos desconhecidos** ao salvar com skops. A saída segura é listar os tipos confiáveis, não trocar para pickle.
