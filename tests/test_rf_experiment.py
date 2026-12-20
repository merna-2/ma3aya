"""Checks that the RF experiment script RUNS and validates its input.

The data here is SYNTHETIC (random numbers in the expected columns). It tests the
code path only; its metrics mean nothing and are never reported anywhere.
Skipped when pandas / scikit-learn are not installed (the engine needs neither).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("pandas")
pytest.importorskip("sklearn")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ml_experiment"))
import rf_experiment as rf  # noqa: E402


def _synthetic_csv(path: Path, n: int = 300, drop: str | None = None) -> Path:
    rng = np.random.default_rng(0)
    df = pd.DataFrame(
        {
            "College_ID": [f"C{i:04d}" for i in range(n)],
            "IQ": rng.integers(80, 140, n),
            "Prev_Sem_Result": rng.uniform(5, 10, n).round(2),
            "CGPA": rng.uniform(5, 10, n).round(2),
            "Academic_Performance": rng.integers(1, 11, n),
            "Internship_Experience": rng.choice(["Yes", "No"], n),
            "Extra_Curricular_Score": rng.integers(0, 11, n),
            "Communication_Skills": rng.integers(1, 11, n),
            "Projects_Completed": rng.integers(0, 6, n),
            "Placement": rng.choice(["Yes", "No"], n, p=[0.3, 0.7]),
        }
    )
    if drop:
        df = df.drop(columns=[drop])
    out = path / "synthetic.csv"
    df.to_csv(out, index=False)
    return out


def test_runs_end_to_end_and_writes_report(tmp_path: Path) -> None:
    csv_path = _synthetic_csv(tmp_path)
    assert rf.main([str(csv_path), "--out", str(tmp_path / "report")]) == 0
    report = (tmp_path / "report" / "rf_report.md").read_text(encoding="utf-8")
    assert "Offline evaluation only" in report and "never a probability of being hired" in report
    data = json.loads((tmp_path / "report" / "rf_results.json").read_text(encoding="utf-8"))
    assert {(r["feature_set"], r["model"]) for r in data["results"]} == {
        (s, m) for s in rf.FEATURE_SETS for m in ("majority_class", "logistic_regression", "random_forest")
    }
    for r in data["results"]:
        for k in ("accuracy", "precision", "recall", "f1"):
            assert 0.0 <= r[k] <= 1.0
        for k in rf.CV_METRICS:  # every CV metric is reported as mean and std over the 5 folds
            assert 0.0 <= r["cv"][k]["mean"] <= 1.0 and r["cv"][k]["std"] >= 0.0
    assert data["class_weight"] == "balanced" and data["cv_folds"] == 5
    assert "PR-AUC (mean ± std)" in report and "±" in report


def test_class_weight_is_applied_and_can_be_switched_off() -> None:
    balanced = rf.models("balanced")
    assert balanced["random_forest"].class_weight == "balanced"
    assert balanced["logistic_regression"][-1].class_weight == "balanced"
    plain = rf.models(None)
    assert plain["random_forest"].class_weight is None


def test_none_option_writes_an_unweighted_run(tmp_path: Path) -> None:
    csv_path = _synthetic_csv(tmp_path)
    out = tmp_path / "r"
    assert rf.main([str(csv_path), "--out", str(out), "--class-weight", "none"]) == 0
    assert json.loads((out / "rf_results.json").read_text(encoding="utf-8"))["class_weight"] is None


def test_iq_and_id_are_never_features() -> None:
    for features in rf.FEATURE_SETS.values():
        assert rf.COL_IQ not in features and rf.COL_ID not in features


def test_missing_column_stops_with_the_real_column_list(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    csv_path = _synthetic_csv(tmp_path, drop="CGPA")
    assert rf.main([str(csv_path), "--out", str(tmp_path / "r")]) == 2
    err = capsys.readouterr().err
    assert "columns not found: ['CGPA']" in err and "columns in the file" in err


def test_bad_yes_no_value_is_rejected(tmp_path: Path) -> None:
    csv_path = _synthetic_csv(tmp_path)
    df = pd.read_csv(csv_path)
    df.loc[0, "Placement"] = "Maybe"
    df.to_csv(csv_path, index=False)
    with pytest.raises(rf.DatasetError):
        rf.load_dataset(csv_path)
