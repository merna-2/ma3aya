"""Week-4 evaluation must not regress (docs/cv_analyzer/eval_week4.md). Synthetic CVs only."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from evaluate_week4 import FIXTURES, evaluate_set  # noqa: E402


@pytest.mark.parametrize("name, precision, recall", [("set_a", 1.0, 0.936), ("set_b", 0.987, 0.987)])
def test_week4_skills_do_not_regress(name, precision, recall):
    totals = evaluate_set(FIXTURES / name)["totals"]
    assert totals["result_correct"] == totals["cvs"]
    assert totals["skills"]["precision"] >= precision
    assert totals["skills"]["recall"] >= recall
    assert totals["typos"]["false_alarms"] == 0
