"""Golden tests: the four fixtures of readiness_spec.md v0.3 §3.1, verbatim."""

from __future__ import annotations

import json
import re
from typing import Any

import pytest
from engine_helpers import ROOT, load_fixtures, make_input

from app.readiness_engine import FORMULA_VERSION, EmployabilityEngine
from app.readiness_engine.rounding import half_up

SPEC = ROOT / "docs" / "readiness" / "readiness_spec.md"
FIX = load_fixtures()
CASE_IDS = [c["id"] for c in FIX["cases"]]
TOL = FIX["tolerance_raw"]


def _case(case_id: str) -> dict[str, Any]:
    return next(c for c in FIX["cases"] if c["id"] == case_id)


def test_fixture_file_matches_spec_block() -> None:
    blocks = re.findall(r"```json\n(.*?)```", SPEC.read_text(encoding="utf-8"), re.S)
    assert json.loads(blocks[0]) == FIX


def test_formula_version_matches_spec() -> None:
    assert FIX["formula_version"] == FORMULA_VERSION == "readiness-0.3"


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_raw_values(case_id: str, engine: EmployabilityEngine) -> None:
    case = _case(case_id)
    r = engine.compute(make_input(case))
    exp = case["expected_raw"]
    assert r.raw.skill_coverage == pytest.approx(exp["skill_coverage"], abs=TOL)
    assert r.raw.assessment_score == pytest.approx(exp["assessment_score"], abs=TOL)
    assert r.raw.general == pytest.approx(exp["general"], abs=TOL)
    assert r.raw.role_fit == pytest.approx(exp["role_fit"], abs=TOL)
    assert r.raw.final == pytest.approx(exp["final"], abs=TOL)


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_display_values(case_id: str, engine: EmployabilityEngine) -> None:
    case = _case(case_id)
    r = engine.compute(make_input(case))
    exp = case["expected_display"]
    assert half_up(r.raw.skill_coverage, 1) == exp["skill_coverage"]
    assert half_up(r.raw.assessment_score, 1) == exp["assessment_score"]
    assert half_up(r.raw.general, 1) == exp["general"]
    assert half_up(r.raw.role_fit, 1) == exp["role_fit"]
    assert r.employability_score == exp["employability_score"]
    assert isinstance(r.employability_score, int)


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_strengths_gaps_next_action(case_id: str, engine: EmployabilityEngine) -> None:
    case = _case(case_id)
    r = engine.compute(make_input(case))
    assert [s.unit_key for s in r.strengths] == case["expected_strengths"]
    assert [g.unit_key for g in r.skill_gaps] == case["expected_gaps"]
    # §2.6: next_action is the first skill gap
    assert r.next_action.type == "improve_skill"
    assert r.next_action.skill is not None
    assert r.next_action.skill.unit_key == case["expected_gaps"][0]


def test_mobile_group_counts_once(engine: EmployabilityEngine) -> None:
    case = _case("D_mobile_alternative_group")
    r = engine.compute(make_input(case))
    assert len(r.units) == case["expected_units"] == 15
    group = next(u for u in r.units if u.key == "mobile_framework")
    assert group.coverage == 1.0
    assert group.weight == 2 and group.demand == pytest.approx(0.6)
    assert group.representative_skill == "flutter_dart"  # highest coverage member
    assert sum(u.weight for u in r.units) == 31
    assert sum(u.demand for u in r.units) == pytest.approx(9.9)
    # Spec §3 D: counting the three members separately would give 62.9, not 67.7
    assert half_up(r.raw.skill_coverage, 1) == 67.7


def test_backend_constants(engine: EmployabilityEngine) -> None:
    r = engine.compute(make_input(_case("B_backend_medium")))
    assert len(r.units) == 20
    assert sum(u.weight for u in r.units) == 44
    assert sum(u.demand for u in r.units) == pytest.approx(14.1)
