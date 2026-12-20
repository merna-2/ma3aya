# Random Forest experiment — College Student Placement Factors (Kaggle)

Generated 2026-12-18 18:59 UTC from `college_student_placement_dataset.csv` by `ml_experiment/rf_experiment.py` (seed 42, class_weight='balanced' for LR and RF, stratified 5-fold CV on the whole file, plus one stratified 80/20 hold-out).

> **Offline evaluation only.** Not used in the Employability Score (`general_ml: not_deployed`). Metrics describe the Kaggle population's own `Placement` label, not Ma3aya students, and are never a probability of being hired.

## Data
- Rows in file: 10000 · used: 10000 · dropped (missing values): 0
- Placed (positive class) overall: 16.6% · hold-out train rows: 8000 · hold-out test rows: 2000
- IQ is excluded from every feature set (SUP-2 proposal). `College_ID` is an identifier and never a feature.

## 1. Headline — PR-AUC vs the baseline (5-fold stratified CV, mean ± std)

PR-AUC does not depend on the 0.5 threshold. The no-skill baseline is the positive rate (0.166); lift = PR-AUC / baseline.

| Feature set | Model | PR-AUC (mean ± std) | Baseline | Lift | ROC-AUC (mean ± std) |
|---|---|---|---|---|---|
| all_except_iq | majority_class | 0.166 ± 0.000 | 0.166 | 1.00× | 0.500 ± 0.000 |
| all_except_iq | logistic_regression | 0.659 ± 0.012 | 0.166 | 3.97× | 0.877 ± 0.008 |
| all_except_iq | random_forest | 0.774 ± 0.010 | 0.166 | 4.67× | 0.921 ± 0.004 |
| ma3aya_feasible | majority_class | 0.166 ± 0.000 | 0.166 | 1.00× | 0.500 ± 0.000 |
| ma3aya_feasible | logistic_regression | 0.233 ± 0.014 | 0.166 | 1.41× | 0.665 ± 0.011 |
| ma3aya_feasible | random_forest | 0.230 ± 0.007 | 0.166 | 1.38× | 0.665 ± 0.008 |
| ma3aya_plus_cgpa | majority_class | 0.166 ± 0.000 | 0.166 | 1.00× | 0.500 ± 0.000 |
| ma3aya_plus_cgpa | logistic_regression | 0.409 ± 0.031 | 0.166 | 2.46× | 0.800 ± 0.009 |
| ma3aya_plus_cgpa | random_forest | 0.369 ± 0.026 | 0.166 | 2.23× | 0.776 ± 0.010 |

## 2. Threshold-dependent metrics at 0.5 (5-fold stratified CV, mean ± std)

Precision, recall and F1 depend on the 0.5 threshold. With few positives they can be 0 even when the model ranks students better than chance (compare with section 1). `class_weight='balanced'` moves the model's scores toward the minority class, so these are not comparable with an unweighted run.

| Feature set | Model | Accuracy | Precision | Recall | F1 |
|---|---|---|---|---|---|
| all_except_iq | majority_class | 0.834 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| all_except_iq | logistic_regression | 0.779 ± 0.009 | 0.414 ± 0.012 | 0.796 ± 0.022 | 0.544 ± 0.013 |
| all_except_iq | random_forest | 0.885 ± 0.003 | 0.670 ± 0.017 | 0.603 ± 0.017 | 0.634 ± 0.008 |
| ma3aya_feasible | majority_class | 0.834 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| ma3aya_feasible | logistic_regression | 0.567 ± 0.009 | 0.234 ± 0.007 | 0.708 ± 0.020 | 0.351 ± 0.011 |
| ma3aya_feasible | random_forest | 0.480 ± 0.007 | 0.236 ± 0.002 | 0.953 ± 0.008 | 0.378 ± 0.003 |
| ma3aya_plus_cgpa | majority_class | 0.834 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| ma3aya_plus_cgpa | logistic_regression | 0.722 ± 0.006 | 0.347 ± 0.007 | 0.764 ± 0.026 | 0.477 ± 0.010 |
| ma3aya_plus_cgpa | random_forest | 0.766 ± 0.017 | 0.369 ± 0.027 | 0.574 ± 0.021 | 0.449 ± 0.025 |

`majority_class` always predicts the most common label: a model has to beat it to be useful.

## 3. Secondary check — one stratified hold-out split (no std: single split)

| Feature set | Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---|---|---|---|---|---|---|
| all_except_iq | majority_class | 0.834 | 0.000 | 0.000 | 0.000 | 0.500 | 0.166 |
| all_except_iq | logistic_regression | 0.794 | 0.435 | 0.798 | 0.563 | 0.883 | 0.664 |
| all_except_iq | random_forest | 0.890 | 0.700 | 0.590 | 0.641 | 0.928 | 0.785 |
| ma3aya_feasible | majority_class | 0.834 | 0.000 | 0.000 | 0.000 | 0.500 | 0.166 |
| ma3aya_feasible | logistic_regression | 0.556 | 0.227 | 0.696 | 0.342 | 0.657 | 0.226 |
| ma3aya_feasible | random_forest | 0.466 | 0.232 | 0.958 | 0.373 | 0.674 | 0.237 |
| ma3aya_plus_cgpa | majority_class | 0.834 | 0.000 | 0.000 | 0.000 | 0.500 | 0.166 |
| ma3aya_plus_cgpa | logistic_regression | 0.732 | 0.359 | 0.783 | 0.492 | 0.807 | 0.417 |
| ma3aya_plus_cgpa | random_forest | 0.774 | 0.379 | 0.563 | 0.453 | 0.778 | 0.358 |

### Confusion matrices (hold-out; rows = actual [not placed, placed], columns = predicted)

- all_except_iq / logistic_regression: [[1324, 344], [67, 265]]
- all_except_iq / random_forest: [[1584, 84], [136, 196]]
- ma3aya_feasible / logistic_regression: [[881, 787], [101, 231]]
- ma3aya_feasible / random_forest: [[614, 1054], [14, 318]]
- ma3aya_plus_cgpa / logistic_regression: [[1204, 464], [72, 260]]
- ma3aya_plus_cgpa / random_forest: [[1362, 306], [145, 187]]

### Random Forest — permutation importance on the hold-out (drop in F1)

**all_except_iq**

| Feature | Mean | Std |
|---|---|---|
| Communication_Skills | 0.278 | 0.015 |
| CGPA | 0.219 | 0.019 |
| Projects_Completed | 0.131 | 0.011 |
| Academic_Performance | -0.004 | 0.010 |
| Internship_Experience | -0.008 | 0.005 |
| Extra_Curricular_Score | -0.010 | 0.015 |
| Prev_Sem_Result | -0.024 | 0.008 |

**ma3aya_feasible**

| Feature | Mean | Std |
|---|---|---|
| Projects_Completed | 0.101 | 0.007 |
| Internship_Experience | 0.000 | 0.000 |

**ma3aya_plus_cgpa**

| Feature | Mean | Std |
|---|---|---|
| CGPA | 0.176 | 0.023 |
| Projects_Completed | 0.099 | 0.015 |
| Internship_Experience | 0.019 | 0.013 |

## How to read this (fill in after looking at the numbers)

- Explain the decision with PR-AUC against the baseline (section 1), not with F1 alone.
- Does Random Forest beat Logistic Regression, and both beat `majority_class`?
- How much PR-AUC is lost from `all_except_iq` to `ma3aya_feasible`, i.e. with only what Ma3aya can collect?
- If F1 is low or 0 at the 0.5 threshold, is PR-AUC clearly above the baseline (signal hidden by the threshold) or close to it (no signal)? Is the gap larger than the ± std?
- Does adding CGPA (`ma3aya_plus_cgpa`) recover it? That is the evidence for SUP-2.

## Limitations
- The dataset is synthetic: its Kaggle page (author Sahil Islam007, MIT license) says it was synthetically generated and may not reflect real-world data. Metrics measure how well a model recovers the generator's rules, not real placement (spec §4.2 L3).
- Population: not Egyptian students or the Egyptian job market.
- The label is the dataset's own placement outcome; its definition and collection method are not documented here.
- No demographic columns, so group fairness cannot be measured on this dataset.
- CV std is across 5 folds of one dataset: it shows split-to-split variation, not uncertainty about real students.
