---
paths:
  - "src/fraudrisk/models/**"
  - "tests/test_model*"
---
# ML rules
- Split by time (train < validation < test). Never shuffle. Fraud is rare (about 0.5 to 3 percent): use PR-AUC, recall at a fixed precision, and a cost-based threshold (missed fraud costs more than a false alarm). Accuracy alone is forbidden.
- Always compare to baselines: a hand-written rule and logistic regression. The gradient boosting model must beat them to be kept.
- Handle imbalance with class weights first; justify anything fancier.
- Check calibration and explain predictions (SHAP or feature importance) for the API.
- Log params, metrics, data window and git commit to MLflow for every run. Register the chosen model.
- Never tune on the test split. Report the test result once.
