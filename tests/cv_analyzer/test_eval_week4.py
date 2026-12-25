"""Week-4 evaluation must not regress (docs/cv_analyzer/eval_week4.md). Synthetic CVs only."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from evaluate_week4 import FIXTURES, evaluate_set  # noqa: E402


@pytest.mark.parametrize("name, precision, recall, levels", [("set_a", 1.0, 0.994, 0.994),
                                                             ("set_b", 1.0, 1.0, 1.0),
                                                             ("heldout", 1.0, 1.0, 0.947)])   # heldout uses the adjudicated key; the OFFICIAL heldout numbers are the raw ones (§10)
def test_week4_does_not_regress(name, precision, recall, levels):
    totals = evaluate_set(FIXTURES / name)["totals"]
    assert totals["result_correct"] == totals["cvs"]
    assert totals["skills"]["precision"] >= precision
    assert totals["skills"]["recall"] >= recall
    assert totals["level_accuracy"] >= levels
    assert totals["unmatched_recall"] >= (0.947 if name == "set_a" else 1.0)  # heldout: first-run numbers, §10
    assert totals["quantified_exact"] == 1.0 and totals["github_correct"] == 1.0
    assert totals["typos"]["false_alarms"] == 0
