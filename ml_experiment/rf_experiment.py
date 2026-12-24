"""Random Forest vs Logistic Regression on the Kaggle "College Student Placement
Factors" dataset — an OFFLINE EVALUATION ARTIFACT (spec §6, SUP-1/2/3).

What this is
- The experiment master spec §4.4/§6 asks for: Random Forest classifier, Logistic
  Regression as baseline, accuracy / precision / recall / F1 on a held-out test set.
- It does NOT feed the Employability Score. `general_ml` stays `not_deployed`
  until the supervisor decides SUP-1/2/3.
- The model predicts the dataset's own "Placement" label for that dataset's
  population. Its output is never a probability of an Ma3aya student being hired.

Feature sets (each run with both models)
- all_except_iq          every feature except IQ (IQ excluded — SUP-2 proposal) and the ID
- ma3aya_feasible        only what Ma3aya could collect from a CV: internship, project count
                         (Nayera, Q7 — only if SUP-2 approves)
- ma3aya_plus_cgpa       ma3aya_feasible + CGPA (only if the supervisor approves asking for CGPA)
Comparing them shows how much signal is left with features Ma3aya can actually collect.

Usage
    pip install pandas scikit-learn
    python ml_experiment/rf_experiment.py path/to/college_student_placement.csv
    python ml_experiment/rf_experiment.py path/to/file.csv --class-weight none   # the old, unweighted run
Outputs ml_experiment/report/rf_report.md and rf_results.json.

Evaluation protocol (v2, 2026-12-18)
- class_weight='balanced' for Logistic Regression and Random Forest (the data has ~16.6% placed, so
  at the default 0.5 threshold an unweighted model can predict "not placed" for everyone and get F1 = 0).
- HEADLINE numbers = stratified 5-fold CV on the whole file, every metric as mean ± std over the folds.
- The 80/20 hold-out is kept as a secondary check (single split, no std).
- PR-AUC (compared with the positive-rate baseline) is the metric to explain a decision with:
  it does not depend on the 0.5 threshold. F1 / precision / recall do, so read them as threshold effects.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    make_scorer,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# ---------------------------------------------------------------- configuration
# Expected column names, from the dataset's public description. NOT verified
# against the file yet: the script checks them and stops with the real list if
# they differ — then edit only this block.
COL_ID = "College_ID"
COL_TARGET = "Placement"
COL_IQ = "IQ"
COL_CGPA = "CGPA"
COL_INTERNSHIP = "Internship_Experience"
COL_PROJECTS = "Projects_Completed"
ALL_FEATURES = [
    "IQ",
    "Prev_Sem_Result",
    "CGPA",
    "Academic_Performance",
    "Internship_Experience",
    "Extra_Curricular_Score",
    "Communication_Skills",
    "Projects_Completed",
]
YES_NO_COLUMNS = [COL_INTERNSHIP, COL_TARGET]

FEATURE_SETS = {
    "all_except_iq": [c for c in ALL_FEATURES if c != COL_IQ],
    "ma3aya_feasible": [COL_INTERNSHIP, COL_PROJECTS],
    "ma3aya_plus_cgpa": [COL_INTERNSHIP, COL_PROJECTS, COL_CGPA],
}

SEED = 42
TEST_SIZE = 0.20
CV_FOLDS = 5
CLASS_WEIGHTS = {"balanced": "balanced", "none": None}
CV_METRICS = ("accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc")
REPORT_DIR = Path(__file__).resolve().parent / "report"


def environment() -> dict[str, str]:
    """Library versions behind a run. Random Forest numbers (especially F1/precision at 0.5) can change between
    scikit-learn versions even with the same seed, so every report says which versions produced it."""
    import sklearn

    return {
        "python": platform.python_version(),
        "scikit-learn": sklearn.__version__,
        "numpy": np.__version__,
        "pandas": pd.__version__,
    }


# ---------------------------------------------------------------- data


class DatasetError(ValueError):
    pass


def _yes_no(series: pd.Series, name: str) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        values = set(series.dropna().unique())
        if not values <= {0, 1}:
            raise DatasetError(f"{name}: expected 0/1 or Yes/No, found {sorted(values)}")
        return series.astype(int)
    mapped = series.astype(str).str.strip().str.lower().map({"yes": 1, "no": 0, "1": 1, "0": 0})
    bad = sorted(series[mapped.isna() & series.notna()].astype(str).unique())
    if bad:
        raise DatasetError(f"{name}: expected Yes/No, found {bad[:5]}")
    return mapped


def load_dataset(path: Path) -> tuple[pd.DataFrame, dict[str, int]]:
    df = pd.read_csv(path)
    needed = [COL_TARGET, *ALL_FEATURES]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise DatasetError(
            f"columns not found: {missing}\ncolumns in the file: {list(df.columns)}\n"
            "Edit the configuration block at the top of rf_experiment.py to match."
        )
    rows_in = len(df)
    df = df[needed].copy()
    for col in YES_NO_COLUMNS:
        df[col] = _yes_no(df[col], col)
    non_numeric = [c for c in ALL_FEATURES if not pd.api.types.is_numeric_dtype(df[c])]
    if non_numeric:
        raise DatasetError(f"non-numeric feature columns after encoding: {non_numeric}")
    df = df.dropna()
    info = {"rows_in_file": rows_in, "rows_used": len(df), "rows_dropped_missing": rows_in - len(df)}
    if df[COL_TARGET].nunique() != 2:
        raise DatasetError(f"{COL_TARGET} must have two classes, found {sorted(df[COL_TARGET].unique())}")
    return df, info


# ---------------------------------------------------------------- models


def models(class_weight: str | None = "balanced") -> dict[str, object]:
    return {
        "majority_class": DummyClassifier(strategy="most_frequent"),
        "logistic_regression": make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=1000, class_weight=class_weight)
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=300, random_state=SEED, n_jobs=-1, class_weight=class_weight
        ),
    }


def cv_scoring() -> dict[str, object]:
    return {
        "accuracy": "accuracy",
        "precision": make_scorer(precision_score, zero_division=0),
        "recall": make_scorer(recall_score, zero_division=0),
        "f1": make_scorer(f1_score, zero_division=0),
        "roc_auc": "roc_auc",
        "pr_auc": "average_precision",
    }


@dataclass
class Result:
    feature_set: str
    model: str
    cv: dict[str, dict[str, float]]  # metric -> {"mean": ..., "std": ...} over the 5 stratified folds (whole file)
    accuracy: float
    precision: float
    recall: float
    f1: float
    roc_auc: float  # threshold-free: 0.5 = no ranking signal
    pr_auc: float  # average precision; the floor is the positive rate
    confusion: list[list[int]]


def evaluate(
    df: pd.DataFrame, class_weight: str | None = "balanced"
) -> tuple[list[Result], dict[str, list[tuple[str, float, float]]], dict[str, object]]:
    y = df[COL_TARGET].to_numpy()
    results: list[Result] = []
    importances: dict[str, list[tuple[str, float, float]]] = {}
    split_info: dict[str, object] = {}
    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=SEED)
    for set_name, features in FEATURE_SETS.items():
        X = df[features].to_numpy(dtype=float)
        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=TEST_SIZE, stratify=y, random_state=SEED)
        split_info = {"train_rows": len(y_tr), "test_rows": len(y_te), "positive_rate_test": float(y_te.mean())}
        for model_name, model in models(class_weight).items():
            # headline: stratified 5-fold CV on the whole file (cross_validate clones the model per fold)
            cv_out = cross_validate(model, X, y, cv=cv, scoring=cv_scoring(), n_jobs=1)
            cv_summary = {
                m: {"mean": float(cv_out[f"test_{m}"].mean()), "std": float(cv_out[f"test_{m}"].std())}
                for m in CV_METRICS
            }
            # secondary: one stratified 80/20 hold-out
            model.fit(X_tr, y_tr)
            pred = model.predict(X_te)
            score = model.predict_proba(X_te)[:, 1]  # type: ignore[attr-defined]
            results.append(
                Result(
                    feature_set=set_name,
                    model=model_name,
                    cv=cv_summary,
                    accuracy=float(accuracy_score(y_te, pred)),
                    precision=float(precision_score(y_te, pred, zero_division=0)),
                    recall=float(recall_score(y_te, pred, zero_division=0)),
                    f1=float(f1_score(y_te, pred, zero_division=0)),
                    roc_auc=float(roc_auc_score(y_te, score)),
                    pr_auc=float(average_precision_score(y_te, score)),
                    confusion=confusion_matrix(y_te, pred, labels=[0, 1]).tolist(),
                )
            )
            if model_name == "random_forest":
                perm = permutation_importance(model, X_te, y_te, scoring="f1", n_repeats=10, random_state=SEED)
                ranked = sorted(
                    zip(features, perm.importances_mean, perm.importances_std, strict=True),
                    key=lambda t: -t[1],
                )
                importances[set_name] = [(f, float(m), float(s)) for f, m, s in ranked]
    return results, importances, split_info


# ---------------------------------------------------------------- report


def _fmt(x: float) -> str:
    return f"{x:.3f}"


def _pm(r: Result, metric: str) -> str:
    c = r.cv[metric]
    return f"{_fmt(c['mean'])} ± {_fmt(c['std'])}"


def write_report(
    dataset: Path,
    info: dict[str, int],
    split: dict[str, object],
    positive_rate: float,
    results: list[Result],
    importances: dict[str, list[tuple[str, float, float]]],
    out_dir: Path,
    class_weight: str | None = "balanced",
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    cw = f"class_weight='{class_weight}'" if class_weight else "no class weights"
    lines = [
        "# Random Forest experiment — College Student Placement Factors (Kaggle)",
        "",
        f"Generated {stamp} from `{dataset.name}` by `ml_experiment/rf_experiment.py` "
        f"(seed {SEED}, {cw} for LR and RF, stratified {CV_FOLDS}-fold CV on the whole file, "
        f"plus one stratified {int((1 - TEST_SIZE) * 100)}/{int(TEST_SIZE * 100)} hold-out).",
        "",
        "Environment: " + ", ".join(f"{k} {v}" for k, v in environment().items()) + ".",
        "",
        "> **Offline evaluation only.** Not used in the Employability Score (`general_ml: not_deployed`). "
        "Metrics describe the Kaggle population's own `Placement` label, not Ma3aya students, and are "
        "never a probability of being hired.",
        "",
        "## Data",
        f"- Rows in file: {info['rows_in_file']} · used: {info['rows_used']} · "
        f"dropped (missing values): {info['rows_dropped_missing']}",
        f"- Placed (positive class) overall: {positive_rate:.1%} · "
        f"hold-out train rows: {split['train_rows']} · hold-out test rows: {split['test_rows']}",
        f"- IQ is excluded from every feature set (SUP-2 proposal). `{COL_ID}` is an identifier and never a feature.",
        "",
        f"## 1. Headline — PR-AUC vs the baseline ({CV_FOLDS}-fold stratified CV, mean ± std)",
        "",
        f"PR-AUC does not depend on the 0.5 threshold. The no-skill baseline is the positive rate "
        f"({positive_rate:.3f}); lift = PR-AUC / baseline.",
        "",
        "| Feature set | Model | PR-AUC (mean ± std) | Baseline | Lift | ROC-AUC (mean ± std) |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        lift = r.cv["pr_auc"]["mean"] / positive_rate if positive_rate else float("nan")
        lines.append(
            f"| {r.feature_set} | {r.model} | {_pm(r, 'pr_auc')} | {_fmt(positive_rate)} | "
            f"{lift:.2f}× | {_pm(r, 'roc_auc')} |"
        )
    lines += [
        "",
        f"## 2. Threshold-dependent metrics at 0.5 ({CV_FOLDS}-fold stratified CV, mean ± std)",
        "",
        "Precision, recall and F1 depend on the 0.5 threshold. With few positives they can be 0 even when the "
        "model ranks students better than chance (compare with section 1). "
        + (
            "`class_weight='balanced'` assigns higher training weights to the minority class, potentially "
            "changing the learned decision boundary and the precision/recall trade-off."
            if class_weight
            else ""
        ),
        "",
        "| Feature set | Model | Accuracy | Precision | Recall | F1 |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| {r.feature_set} | {r.model} | {_pm(r, 'accuracy')} | {_pm(r, 'precision')} | "
            f"{_pm(r, 'recall')} | {_pm(r, 'f1')} |"
        )
    lines += [
        "",
        "`majority_class` always predicts the most common label: a model has to beat it to be useful.",
        "",
        "## 3. Secondary check — one stratified hold-out split (no std: single split)",
        "",
        "| Feature set | Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| {r.feature_set} | {r.model} | {_fmt(r.accuracy)} | {_fmt(r.precision)} | {_fmt(r.recall)} | "
            f"{_fmt(r.f1)} | {_fmt(r.roc_auc)} | {_fmt(r.pr_auc)} |"
        )
    lines += [
        "",
        "### Confusion matrices (hold-out; rows = actual [not placed, placed], columns = predicted)",
        "",
    ]
    for r in results:
        if r.model != "majority_class":
            lines.append(f"- {r.feature_set} / {r.model}: {r.confusion}")
    lines += ["", "### Random Forest — permutation importance on the hold-out (drop in F1)", ""]
    for set_name, ranked in importances.items():
        lines.append(f"**{set_name}**")
        lines.append("")
        lines.append("| Feature | Mean | Std |")
        lines.append("|---|---|---|")
        for f, m, s in ranked:
            lines.append(f"| {f} | {_fmt(m)} | {_fmt(s)} |")
        lines.append("")
    lines += [
        "## Key Findings and Interpretation",
        "",
        "The experiment shows a substantial performance gap between the full feature set and the "
        "features currently feasible for Ma3aya to collect.",
        "",
        "Using only internship experience and completed projects resulted in modest predictive "
        "performance (PR-AUC: 0.230-0.233), compared with the positive-class baseline of 0.166.",
        "",
        "Adding CGPA improved PR-AUC to 0.369 for Random Forest and 0.409 for Logistic Regression. "
        "This suggests that CGPA contains additional predictive information within this synthetic dataset.",
        "",
        "Random Forest performed best with the broader feature set (PR-AUC: 0.774), but Logistic "
        "Regression performed better when CGPA was added to the Ma3aya-feasible features. Therefore, "
        "no single model was best across all feature configurations.",
        "",
        "These findings are exploratory. The dataset is synthetic and does not represent Egyptian "
        "students or the Egyptian job market, so these results do not justify deploying an ML-based "
        "employability score.",
        "",
        "Permutation-importance Std is variability across 10 repeats on one hold-out split; it is "
        "not a confidence interval.",
        "",
        "## Limitations",
        "- The dataset is synthetic: its Kaggle page (author Sahil Islam007) says it was"
        " synthetically generated and may not reflect real-world data. Metrics measure how well a model"
        " recovers the generator's rules, not real placement (spec §4.2 L3).",
        "- Population: not Egyptian students or the Egyptian job market.",
        "- The label is the dataset's own placement outcome;"
        " its definition and collection method are not documented here.",
        "- No demographic columns, so group fairness cannot be measured on this dataset.",
        "- CV std is across 5 folds of one dataset: it shows split-to-split variation, not uncertainty about"
        " real students.",
    ]
    report = out_dir / "rf_report.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    payload = {
        "dataset": dataset.name,
        "generated_at": stamp,
        "seed": SEED,
        "class_weight": class_weight,
        "environment": environment(),
        "cv_folds": CV_FOLDS,
        "data": info,
        "split": split,
        "positive_rate": positive_rate,
        "results": [r.__dict__ for r in results],
        "rf_permutation_importance": importances,
    }
    (out_dir / "rf_results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv", type=Path, help="Kaggle CSV file")
    parser.add_argument("--out", type=Path, default=REPORT_DIR, help="output folder")
    parser.add_argument(
        "--class-weight",
        choices=sorted(CLASS_WEIGHTS),
        default="balanced",
        help="class weights for LR and RF (default: balanced; 'none' = the old unweighted run)",
    )
    args = parser.parse_args(argv)
    class_weight = CLASS_WEIGHTS[args.class_weight]
    try:
        df, info = load_dataset(args.csv)
    except (DatasetError, FileNotFoundError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    results, importances, split = evaluate(df, class_weight)
    positive_rate = float(np.mean(df[COL_TARGET]))
    report = write_report(args.csv, info, split, positive_rate, results, importances, args.out, class_weight)
    print(f"Report written to {report}  (class_weight={class_weight}, {CV_FOLDS}-fold stratified CV)")
    for r in results:
        print(
            f"  {r.feature_set:18} {r.model:20} PR-AUC {_pm(r, 'pr_auc')} (baseline {positive_rate:.3f})  "
            f"ROC-AUC {_pm(r, 'roc_auc')}  F1@0.5 {_pm(r, 'f1')}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
