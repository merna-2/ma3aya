"""Week-4 evaluation of the CV Analyzer on real files (PDF/DOCX/PNG/JPG) with an answer key.

    python scripts/evaluate_week4.py                       # both sets in tests/cv_analyzer/fixtures/eval_week4
    python scripts/evaluate_week4.py --set set_a --details # one set, with every difference listed
    python scripts/evaluate_week4.py --json out.json       # machine-readable result

Each set folder holds CV-XX.<ext> files and an answer_key.json in the format of
docs/cv_analyzer/eval_week4.md. A key entry without a file is skipped and reported.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cv_analyzer import CVProcessingError  # noqa: E402
from cv_analyzer.analyzer import analyze_file  # noqa: E402

FIXTURES = ROOT / "tests" / "cv_analyzer" / "fixtures" / "eval_week4"
SETS = ("set_a", "set_b", "heldout")
# The key uses a few section names that the analyzer files under another canonical name.
SECTION_ALIASES = {"courses": "training", "volunteering": "activities"}


def evaluate_set(folder: Path) -> dict:
    key = json.loads((folder / "answer_key.json").read_text(encoding="utf-8"))
    rows, missing_files = [], []
    for cv_id, expected in key.items():
        files = sorted(p for p in folder.glob(f"{cv_id}.*") if p.suffix.lower() != ".json")
        if not files:
            missing_files.append(cv_id)
            continue
        rows.append(evaluate_cv(cv_id, files[0], expected))
    return {"rows": rows, "missing_files": missing_files, "totals": totals(rows)}


def evaluate_cv(cv_id: str, path: Path, expected: dict) -> dict:
    row = {"cv": cv_id, "file": path.name, "expected_result": expected["expected_result"]}
    try:
        analysis = analyze_file(path.read_bytes(), path.name)
    except CVProcessingError as exc:
        row["result"] = "rejected_not_english" if exc.code == "CV_NOT_ENGLISH" else f"error:{exc.code}"
        row["result_ok"] = row["result"] == expected["expected_result"]
        return row
    row["result"] = "analyzed"
    row["result_ok"] = expected["expected_result"] == "analyzed"

    found = {s.skill_code: s.level for s in analysis.skills}
    want = {s["skill_code"]: s["level"] for s in expected["expected_skills"]}
    tp = sorted(found.keys() & want.keys())
    row["skills"] = {
        "tp": tp,
        "fp": sorted(found.keys() - want.keys()),
        "fn": sorted(want.keys() - found.keys()),
        "level_wrong": {k: {"expected": want[k], "found": found[k]} for k in tp if want[k] != found[k]},
    }

    unmatched = [u.lower() for u in analysis.unmatched_terms]
    exp_un = expected.get("expected_unmatched", [])
    row["unmatched"] = {
        "expected": exp_un,
        "missed": [u for u in exp_un if not any(u.lower() == x or u.lower() in x for x in unmatched)],
        "found": analysis.unmatched_terms,
    }

    breakdown = {c["criterion"]: c for c in analysis.cv_score["breakdown"]}
    spelling = breakdown["spelling"]
    flagged = spelling["details"].get("misspelled", []) if spelling["status"] == "evaluated" else []
    planted = [t.lower() for t in expected.get("planted_typos", [])]
    row["typos"] = {
        "planted": planted,
        "caught": [t for t in planted if t in flagged],
        "missed": [t for t in planted if t not in flagged],
        "false_alarms": [w for w in flagged if w not in planted],
    }
    row["quantified"] = {"expected": expected.get("quantified_lines"),
                         "found": breakdown["quantified_achievements"]["details"].get("quantified_lines")}
    row["github"] = {"expected": expected.get("has_github_link"),
                     "found": breakdown["github_link"]["points"] == breakdown["github_link"]["max"]}
    exp_sections = {SECTION_ALIASES.get(s, s) for s in expected.get("sections_present", [])}
    row["sections"] = {"missed": sorted(exp_sections - set(analysis.sections_found)),
                       "extra": sorted(set(analysis.sections_found) - exp_sections - {"other"})}
    row["cv_score"] = analysis.cv_score["value"]
    row["method"] = analysis.extraction["method"]
    return row


def totals(rows: list[dict]) -> dict:
    analyzed = [r for r in rows if r["result"] == "analyzed" and r["result_ok"]]
    tp = sum(len(r["skills"]["tp"]) for r in analyzed)
    fp = sum(len(r["skills"]["fp"]) for r in analyzed)
    fn = sum(len(r["skills"]["fn"]) for r in analyzed)
    level_ok = sum(len(r["skills"]["tp"]) - len(r["skills"]["level_wrong"]) for r in analyzed)
    exp_un = sum(len(r["unmatched"]["expected"]) for r in analyzed)
    planted = sum(len(r["typos"]["planted"]) for r in analyzed)
    q = [r["quantified"] for r in analyzed if r["quantified"]["expected"] is not None]

    def ratio(a, b):
        return round(a / b, 3) if b else None

    return {
        "cvs": len(rows),
        "result_correct": sum(r["result_ok"] for r in rows),
        "skills": {"tp": tp, "fp": fp, "fn": fn, "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn)},
        "level_accuracy": ratio(level_ok, tp),
        "unmatched_recall": ratio(exp_un - sum(len(r["unmatched"]["missed"]) for r in analyzed), exp_un),
        "typos": {"planted": planted, "caught": sum(len(r["typos"]["caught"]) for r in analyzed),
                  "false_alarms": sum(len(r["typos"]["false_alarms"]) for r in analyzed)},
        "quantified_exact": ratio(sum(x["expected"] == x["found"] for x in q), len(q)),
        "github_correct": ratio(sum(r["github"]["expected"] == r["github"]["found"] for r in analyzed), len(analyzed)),
        "sections_missed": sum(len(r["sections"]["missed"]) for r in analyzed),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", choices=SETS, action="append")
    parser.add_argument("--details", action="store_true")
    parser.add_argument("--json")
    args = parser.parse_args()
    results = {name: evaluate_set(FIXTURES / name) for name in (args.set or SETS)}
    for name, result in results.items():
        print(f"\n===== {name}: {json.dumps(result['totals'])}")
        if result["missing_files"]:
            print(f"  no file for: {', '.join(result['missing_files'])}")
        if args.details:
            for r in result["rows"]:
                if r["result"] != "analyzed":
                    print(f"  {r['cv']}: {r['result']} (expected {r['expected_result']})")
                    continue
                s, t = r["skills"], r["typos"]
                print(f"  {r['cv']} [{r['method']}, score {r['cv_score']}] fp={s['fp']} fn={s['fn']} "
                      f"level={s['level_wrong']} unmatched_missed={r['unmatched']['missed']} "
                      f"typos_missed={t['missed']} false_typos={t['false_alarms']} "
                      f"quant={r['quantified']['expected']}/{r['quantified']['found']} "
                      f"github={r['github']['expected']}/{r['github']['found']} sections_missed={r['sections']['missed']}")
    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
