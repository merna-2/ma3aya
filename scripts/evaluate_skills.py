"""Precision / recall of skill extraction on the labelled sample CVs.

    python scripts/evaluate_skills.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cv_analyzer.analyzer import analyze_text  # noqa: E402

FIXTURES = ROOT / "tests" / "cv_analyzer" / "fixtures" / "cs_cvs"


def evaluate() -> dict:
    expected = json.loads((FIXTURES / "expected.json").read_text(encoding="utf-8"))
    rows, tp_all, fp_all, fn_all = [], 0, 0, 0
    for name, case in expected.items():
        if name.startswith("_"):
            continue
        found = analyze_text((FIXTURES / f"{name}.txt").read_text(encoding="utf-8")).skill_codes
        want = set(case["skills"])
        tp, fp, fn = found & want, found - want, want - found
        tp_all, fp_all, fn_all = tp_all + len(tp), fp_all + len(fp), fn_all + len(fn)
        rows.append({"cv": name, "tp": len(tp), "false_positives": sorted(fp), "missed": sorted(fn),
                     "gaps": case.get("gaps", {})})
    return {
        "rows": rows,
        "precision": tp_all / (tp_all + fp_all) if tp_all + fp_all else 0.0,
        "recall": tp_all / (tp_all + fn_all) if tp_all + fn_all else 0.0,
        "tp": tp_all, "fp": fp_all, "fn": fn_all,
    }


if __name__ == "__main__":
    result = evaluate()
    for row in result["rows"]:
        print(f"{row['cv']:<22} correct={row['tp']:<3} extra={row['false_positives']} missed={row['missed']}")
    print(f"\nprecision={result['precision']:.3f}  recall={result['recall']:.3f}  "
          f"(tp={result['tp']} fp={result['fp']} fn={result['fn']})")
