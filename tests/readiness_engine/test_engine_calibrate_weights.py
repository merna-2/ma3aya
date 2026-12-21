"""calibrate_weights.py (SUP-6): statistics and the decision rule, on made-up numbers.

The numbers here are invented to exercise the code; they are not results and are never reported.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "readiness"))
import calibrate_weights as cw  # noqa: E402


def test_spearman_and_ranks() -> None:
    assert cw.ranks([10, 20, 20, 30]) == [1.0, 2.5, 2.5, 4.0]
    assert cw.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert cw.spearman([1, 2, 3, 4], [40, 30, 20, 10]) == pytest.approx(-1.0)


def test_kendalls_w_perfect_and_opposite() -> None:
    same = {"r1": {"a": 1, "b": 2, "c": 3}, "r2": {"a": 2, "b": 3, "c": 5}}
    assert cw.kendalls_w(same) == pytest.approx(1.0)
    opposite = {"r1": {"a": 1, "b": 2, "c": 3}, "r2": {"a": 3, "b": 2, "c": 1}}
    assert cw.kendalls_w(opposite) == pytest.approx(0.0)


def test_final_with_default_weights_matches_the_engine_formula() -> None:
    c = {"skill_coverage": 46.6, "cv_score": 65, "assessment_score": 50.0, "role_fit": 48.0}  # spec Example B
    assert cw.final(c, cw.DEFAULT) == pytest.approx(0.70 * (0.40 * 46.6 + 0.30 * 65 + 0.30 * 50.0) + 0.30 * 48.0)


def test_grid_respects_bounds() -> None:
    g = cw.grid()
    assert all(abs(w["w_sc"] + w["w_cv"] + w["w_as"] - 1) < 1e-9 for w in g)
    assert all(min(w["w_sc"], w["w_cv"], w["w_as"]) >= 0.10 - 1e-9 for w in g)
    assert {w["alpha"] for w in g} == {0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9}
    assert cw.DEFAULT in g


def _profiles(n: int = 8) -> list[dict[str, str]]:
    return [{"profile_id": f"p{i}", "skill_coverage": str(10 * i), "cv_score": str(40 + 5 * i),
             "assessment_score": str(30 + 7 * i), "role_fit": str(12 * i)} for i in range(n)]


def test_keeps_defaults_when_raters_disagree() -> None:
    comps = _profiles()
    ratings = [{"profile_id": f"p{i}", "rater_id": "r1", "rating": str(1 + i % 5)} for i in range(8)]
    ratings += [{"profile_id": f"p{i}", "rater_id": "r2", "rating": str(5 - i % 5)} for i in range(8)]
    result = cw.analyse(comps, ratings)
    assert result["recommendation"] == "keep default weights"


def test_rejects_ratings_outside_the_scale() -> None:
    with pytest.raises(ValueError):
        cw.analyse(_profiles(), [{"profile_id": "p1", "rater_id": "r1", "rating": "7"}])
