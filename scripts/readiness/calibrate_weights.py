"""Expert validation and weight calibration for the Employability Score (SUP-6).

Inputs (no personal data, profile ids only):
  components.csv  profile_id, skill_coverage, cv_score, assessment_score, role_fit
                  (the engine's `components` for each anonymised profile)
  ratings.csv     profile_id, rater_id, rating   (1..5, rated blind: raters never see the score)

What it reports:
  1. Agreement between raters: Kendall's W (0 = none, 1 = perfect).
  2. Spearman rho between the CURRENT score and the mean expert rating.
  3. A grid search over the General weights (w_sc, w_cv, w_as, step 0.05, each >= 0.10, sum 1)
     and alpha (0.50..0.90), scored by leave-one-profile-out cross-validation, so the weights
     are judged on profiles they were not fitted on.
  4. A recommendation under the decision rule in docs/readiness/validation_plan.md §6:
     change the weights only if raters agree (W >= 0.5), the current score already correlates
     (rho >= 0.3), and the cross-validated rho improves by at least 0.05. Otherwise keep the
     defaults and report the numbers as they are.

Usage
    python scripts/readiness/calibrate_weights.py components.csv ratings.csv
    python scripts/readiness/calibrate_weights.py components.csv ratings.csv --json result.json

Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path
from typing import Any

DEFAULT = {"w_sc": 0.40, "w_cv": 0.30, "w_as": 0.30, "alpha": 0.70}  # D-P1, D-C2
MIN_W, MIN_RHO, MIN_GAIN = 0.5, 0.3, 0.05  # decision rule, validation_plan.md §6
STEP = 0.05


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def ranks(values: list[float]) -> list[float]:
    """Average ranks (ties share the mean rank), 1-based."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return out


def pearson(x: list[float], y: list[float]) -> float:
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    return 0.0 if sxx == 0 or syy == 0 else sxy / (sxx * syy) ** 0.5


def spearman(x: list[float], y: list[float]) -> float:
    return pearson(ranks(x), ranks(y))


def kendalls_w(table: dict[str, dict[str, float]]) -> float:
    """table[rater][profile] = rating; only profiles every rater rated are used (no tie correction)."""
    raters = list(table)
    common = sorted(set.intersection(*(set(t) for t in table.values()))) if raters else []
    m, n = len(raters), len(common)
    if m < 2 or n < 2:
        return float("nan")
    rank_rows = [ranks([table[r][p] for p in common]) for r in raters]
    totals = [sum(row[i] for row in rank_rows) for i in range(n)]
    mean = sum(totals) / n
    s = sum((t - mean) ** 2 for t in totals)
    return 12 * s / (m**2 * (n**3 - n))


def final(c: dict[str, float], w: dict[str, float]) -> float:
    general = w["w_sc"] * c["skill_coverage"] + w["w_cv"] * c["cv_score"] + w["w_as"] * c["assessment_score"]
    return w["alpha"] * general + (1 - w["alpha"]) * c["role_fit"]


def grid() -> list[dict[str, float]]:
    steps = [round(STEP * k, 2) for k in range(int(round(1 / STEP)) + 1)]
    out = []
    for w_sc, w_cv in product(steps, steps):
        w_as = round(1 - w_sc - w_cv, 2)
        if min(w_sc, w_cv, w_as) < 0.10 - 1e-9:
            continue
        for k in range(9):
            out.append({"w_sc": w_sc, "w_cv": w_cv, "w_as": w_as, "alpha": round(0.50 + STEP * k, 2)})
    return out



def rho_for(ids: list[str], comps: dict[str, dict[str, float]], target: dict[str, float], w: dict[str, float]) -> float:
    return spearman([final(comps[p], w) for p in ids], [target[p] for p in ids])


def loo_rho(ids: list[str], comps: dict[str, dict[str, float]], target: dict[str, float], candidates: list[dict[str, float]]) -> float:
    """Leave-one-profile-out: fit weights on n-1 profiles, score the left-out one; rho over all predictions."""
    preds = []
    for left in ids:
        train = [p for p in ids if p != left]
        best = max(candidates, key=lambda w: rho_for(train, comps, target, w))
        preds.append(final(comps[left], best))
    return spearman(preds, [target[p] for p in ids])


def analyse(components: list[dict[str, str]], ratings: list[dict[str, str]]) -> dict[str, Any]:
    comps = {
        r["profile_id"]: {k: float(r[k]) for k in ("skill_coverage", "cv_score", "assessment_score", "role_fit")}
        for r in components
    }
    table: dict[str, dict[str, float]] = defaultdict(dict)
    for r in ratings:
        rating = float(r["rating"])
        if not 1 <= rating <= 5:
            raise ValueError(f"rating out of 1..5: {r}")
        table[r["rater_id"]][r["profile_id"]] = rating
    per_profile: dict[str, list[float]] = defaultdict(list)
    for rater in table.values():
        for p, v in rater.items():
            per_profile[p].append(v)
    ids = sorted(p for p in per_profile if p in comps)
    if len(ids) < 5:
        raise ValueError("need at least 5 rated profiles with components")
    target = {p: sum(per_profile[p]) / len(per_profile[p]) for p in ids}

    candidates = grid()
    w = kendalls_w(dict(table))
    rho_now = rho_for(ids, comps, target, DEFAULT)
    best_all = max(candidates, key=lambda c: rho_for(ids, comps, target, c))
    cv_best = loo_rho(ids, comps, target, candidates)
    cv_default = rho_now  # defaults are not fitted, so their in-sample rho is already out-of-sample
    change = w >= MIN_W and rho_now >= MIN_RHO and cv_best - cv_default >= MIN_GAIN
    return {
        "profiles": len(ids),
        "raters": len(table),
        "kendalls_w": round(w, 3),
        "rho_current_weights": round(rho_now, 3),
        "rho_best_cross_validated": round(cv_best, 3),
        "best_weights_all_profiles": best_all,
        "default_weights": DEFAULT,
        "recommendation": "change weights" if change else "keep default weights",
        "rule": {"min_kendalls_w": MIN_W, "min_rho_current": MIN_RHO, "min_gain": MIN_GAIN},
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("components", type=Path)
    p.add_argument("ratings", type=Path)
    p.add_argument("--json", type=Path, help="also write the result as JSON")
    args = p.parse_args(argv)
    try:
        result = analyse(read_csv(args.components), read_csv(args.ratings))
    except (KeyError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    for k, v in result.items():
        print(f"{k}: {v}")
    if args.json:
        args.json.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
