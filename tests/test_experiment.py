"""End-to-end experiment on made-up data, with MLflow writing to a temporary folder."""

import subprocess

import mlflow
import numpy as np
import pandas as pd
import pytest
from mlflow import MlflowClient
from model_data import make_df

from fraudrisk.models.calibration import fit_calibrator
from fraudrisk.models.experiment import calibrate_on_validation, pick_learned_model, run_experiment
from fraudrisk.models.metrics import pr_auc
from fraudrisk.models.tracking import REGISTERED_MODEL, data_window, git_info, log_experiment


@pytest.fixture(scope="module")
def experiment():
    return run_experiment(make_df())


def test_chosen_model_is_a_learned_one_picked_on_validation(experiment):
    val = experiment["result"]["validation"]
    learned = {m: v["pr_auc"] for m, v in val.items() if m != "rule"}
    assert experiment["model_name"] == max(learned, key=learned.get)


def test_calibrator_is_fitted_on_validation_only(experiment):
    result = experiment["result"]
    name = experiment["model_name"]
    y_v = result["splits"]["validation"]["is_fraud"].to_numpy()
    s_v = result["scores"][name]["validation"]
    s_t = result["scores"][name]["test"]
    y_t = result["splits"]["test"]["is_fraud"].to_numpy()
    base = calibrate_on_validation(y_v, s_v, y_t, s_t)
    flipped = calibrate_on_validation(y_v, s_v, 1 - y_t, s_t)  # same validation, other test labels
    grid = np.linspace(0.01, 0.99, 50)
    assert np.array_equal(base["calibrator"](grid), flipped["calibrator"](grid))
    assert base["threshold"] == flipped["threshold"]


def test_platt_keeps_the_ranking_but_isotonic_can_create_ties(experiment):
    result, name = experiment["result"], experiment["model_name"]
    y_v = result["splits"]["validation"]["is_fraud"].to_numpy()
    s_v = result["scores"][name]["validation"]
    s_t = result["scores"][name]["test"]
    y_t = result["splits"]["test"]["is_fraud"].to_numpy()
    platt = fit_calibrator("platt", s_v, y_v)(s_t)
    isotonic = fit_calibrator("isotonic", s_v, y_v)(s_t)
    assert pr_auc(y_t, platt) == pytest.approx(pr_auc(y_t, s_t), abs=1e-3)
    # the staircase merges many different scores into the same value: ranking detail is lost
    assert len(np.unique(isotonic)) < len(np.unique(s_t)) / 4


def test_run_is_logged_with_params_metrics_tags_and_model(experiment, tmp_path, monkeypatch):
    uri = f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    monkeypatch.chdir(tmp_path)  # artifacts go to the temporary folder, not the repo
    mlflow.set_tracking_uri(uri)
    run_id = log_experiment(experiment)
    client = MlflowClient(uri)
    run = client.get_run(run_id)
    for p in (
        "seed",
        "valid_start",
        "test_start",
        "data_train_start",
        "data_test_end",
        "data_train_rows",
        "calibration_method",
        "cost_fn",
    ):
        assert p in run.data.params, p
    for m in ("valid_gradient_boosting_pr_auc", "test_brier_before", "test_brier_after"):
        assert m in run.data.metrics, m
    assert "git_commit" in run.data.tags and run.data.tags["data"] == "synthetic"
    versions = client.search_model_versions(f"name='{REGISTERED_MODEL}'")
    assert len(versions) == 1
    # the model must be loadable in the generic MLflow format, with a signature (the API needs it)
    info = client.get_model_version(REGISTERED_MODEL, versions[0].version)
    logged = mlflow.models.get_model_info(f"models:/{REGISTERED_MODEL}/{info.version}")
    assert "python_function" in logged.flavors
    assert logged.signature is not None
    artifacts = {a.path for a in client.list_artifacts(run_id)}
    assert {"reliability.png", "shap_importance.csv", "example_reasons.json"} <= artifacts


def test_git_info_has_the_expected_keys():
    info = git_info()
    assert set(info) == {"git_commit", "git_dirty"}


def test_git_info_survives_a_machine_without_git(monkeypatch):
    def no_git(cmd, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", no_git)
    assert git_info() == {"git_commit": "unknown", "git_dirty": "False"}


def test_method_threshold_and_calibrator_ignore_the_test_split(experiment):
    result, name = experiment["result"], experiment["model_name"]
    y_v = result["splits"]["validation"]["is_fraud"].to_numpy()
    s_v = result["scores"][name]["validation"]
    s_t = result["scores"][name]["test"]
    y_t = result["splits"]["test"]["is_fraud"].to_numpy()
    base = calibrate_on_validation(y_v, s_v, y_t, s_t)
    other = calibrate_on_validation(y_v, s_v, 1 - y_t, s_t * 0.5)  # test labels and scores altered
    assert base["method"] == other["method"]
    assert base["threshold"] == other["threshold"]
    assert base["validation_briers"] == other["validation_briers"]


def test_pick_learned_model_never_returns_the_rule_even_when_it_wins():
    result = {
        "validation": {
            "rule": {"pr_auc": 0.99},
            "logistic_regression": {"pr_auc": 0.5},
            "gradient_boosting": {"pr_auc": 0.7},
        },
        "models": {"logistic_regression": object(), "gradient_boosting": object()},
    }
    assert pick_learned_model(result) == "gradient_boosting"


def test_data_window_reports_dates_rows_and_fraud_rate_per_split():
    part = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(["2026-01-01", "2026-01-03"]),
            "is_fraud": [True, False],
        }
    )
    window = data_window({"train": part})
    assert window == {
        "data_train_start": "2026-01-01 00:00:00",
        "data_train_end": "2026-01-03 00:00:00",
        "data_train_rows": "2",
        "data_train_fraud_rate": "0.5000",
    }


@pytest.mark.parametrize(
    ("commit_out", "status_out", "expected"),
    [
        ("abc123\n", "", {"git_commit": "abc123", "git_dirty": "False"}),
        ("abc123\n", " M file.py\n", {"git_commit": "abc123", "git_dirty": "True"}),
    ],
)
def test_git_info_reports_commit_and_dirty_flag(monkeypatch, commit_out, status_out, expected):
    def fake_run(cmd, **kwargs):
        out = commit_out if cmd[1] == "rev-parse" else status_out
        return subprocess.CompletedProcess(cmd, 0, stdout=out)

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert git_info() == expected


def test_git_info_without_git_gives_unknown(monkeypatch):
    def fake_run(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 128, stdout="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert git_info()["git_commit"] == "unknown"
