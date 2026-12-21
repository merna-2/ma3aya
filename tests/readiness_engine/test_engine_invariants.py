"""Spec §3.1 property tests + boundary/edge cases (§1.1, §2.1, open items O-*)."""

from __future__ import annotations

from typing import Any

import pytest
from engine_helpers import TAXONOMY, attempt_from_spec, load_fixtures, make_input

from app.readiness_engine import (
    AssessmentAttempt,
    AssessmentItem,
    DemandTable,
    EmployabilityEngine,
    InvalidDataError,
    Requirement,
    StudentSkill,
    Track,
)
from app.readiness_engine.assessment import assessment_score
from app.readiness_engine.rounding import half_up, half_up_int
from app.readiness_engine.scoring import final_raw
from app.readiness_engine.taxonomy_csv import load_track

CASES = {c["id"]: c for c in load_fixtures()["cases"]}
B = CASES["B_backend_medium"]
D = CASES["D_mobile_alternative_group"]


def _with_skills(case: dict[str, Any], skills: dict[str, int]) -> dict[str, Any]:
    return {**case, "skills": skills}


# ---------------------------------------------------------------- properties


def test_determinism(engine: EmployabilityEngine) -> None:
    a = engine.compute(make_input(B))
    b = engine.compute(make_input(B))
    assert a == b


def test_all_levels_zero_is_valid_zero_coverage(engine: EmployabilityEngine) -> None:
    case = _with_skills(B, {code: 0 for code in B["skills"]})
    r = engine.compute(make_input(case))
    assert r.raw.skill_coverage == 0.0 and r.raw.role_fit == 0.0
    # general = 0.30·65 + 0.30·50 = 34.5 → final = 0.70·34.5 = 24.15 → 24
    assert r.raw.general == pytest.approx(34.5)
    assert r.employability_score == 24


def test_all_units_at_target_gives_100(engine: EmployabilityEngine) -> None:
    track = load_track(TAXONOMY, "backend")
    assert track is not None
    skills = {r.skill_code: r.target_level for r in track.requirements}
    r = engine.compute(make_input(_with_skills(B, skills)))
    assert r.raw.skill_coverage == pytest.approx(100.0)
    assert r.raw.role_fit == pytest.approx(100.0)
    assert r.skill_gaps == ()
    assert r.next_action.type == "maintain" and r.next_action.skill is None


def test_level_above_target_is_capped(engine: EmployabilityEngine) -> None:
    base = engine.compute(make_input(B))
    boosted = engine.compute(make_input(_with_skills(B, {**B["skills"], "python": 3})))  # target 2
    assert boosted.raw == base.raw


def test_half_up_boundary() -> None:
    assert round(52.5) == 52  # Python default: banker's rounding — must NOT be used
    assert half_up_int(52.5) == 53
    assert half_up_int(final_raw(52.5, 52.5)) == 53
    assert half_up(0.665, 2) == 0.67 and half_up(46.55, 1) == 46.6


def test_non_required_skills_do_not_affect_score(engine: EmployabilityEngine) -> None:
    base = engine.compute(make_input(B))
    extra = engine.compute(make_input(_with_skills(B, {**B["skills"], "react": 3, "kubernetes": 3})))
    assert extra.raw == base.raw
    assert extra.strengths == base.strengths and extra.skill_gaps == base.skill_gaps


# ---------------------------------------------------------------- alternative groups


def test_group_member_already_full_extra_member_changes_nothing(engine: EmployabilityEngine) -> None:
    base = engine.compute(make_input(D))
    more = engine.compute(make_input(_with_skills(D, {**D["skills"], "react_native": 2})))
    assert more.raw == base.raw


def test_group_coverage_is_best_member(engine: EmployabilityEngine) -> None:
    skills = {k: v for k, v in D["skills"].items() if k != "flutter_dart"}  # kotlin=1 only
    r = engine.compute(make_input(_with_skills(D, skills)))
    group = next(u for u in r.units if u.key == "mobile_framework")
    assert group.coverage == 0.5 and group.representative_skill == "android_kotlin"


def test_group_tie_takes_first_member_in_csv_order(engine: EmployabilityEngine) -> None:
    skills = {k: v for k, v in D["skills"].items() if k not in ("flutter_dart", "android_kotlin")}
    r = engine.compute(make_input(_with_skills(D, skills)))
    group = next(u for u in r.units if u.key == "mobile_framework")
    assert group.coverage == 0.0 and group.representative_skill == "flutter_dart"


# ---------------------------------------------------------------- assessment


def test_assessment_uses_attempt_own_max_points() -> None:
    # 2 easy (1 right) + 1 hard (right) → earned 4 of max 5 → 80
    attempt = attempt_from_spec("backend", {"easy": [1, 2], "hard": [1, 1]})
    assert assessment_score(attempt) == pytest.approx(80.0)


def test_unanswered_counts_as_incorrect() -> None:
    items = (AssessmentItem("q1", "medium", True), AssessmentItem("q2", "medium", False))
    assert assessment_score(AssessmentAttempt("backend", items)) == pytest.approx(50.0)


# ---------------------------------------------------------------- skill records


def test_highest_level_across_sources(engine: EmployabilityEngine) -> None:
    skills = (
        StudentSkill("auth_jwt", 1, "CV"),
        StudentSkill("auth_jwt", 2, "ASSESSMENT"),
        StudentSkill("auth_jwt", 0, "CV"),  # duplicate record, lower
    )
    r = engine.compute(make_input(B, student_skills=skills))
    unit = next(u for u in r.units if u.key == "auth_jwt")
    assert unit.current_level == 2 and unit.coverage == 1.0


def test_unknown_skill_code_ignored_with_warning(engine: EmployabilityEngine) -> None:
    base = engine.compute(make_input(B))
    inp = make_input(B)
    inp2 = make_input(B, student_skills=(*inp.student_skills, StudentSkill("cobol_wizardry", 3, "CV")))
    r = engine.compute(inp2)
    assert r.raw == base.raw
    assert r.warnings == ("unknown skill_code ignored: cobol_wizardry",)


# ---------------------------------------------------------------- data errors (→ 500, never clamped)


@pytest.mark.parametrize("bad_level", [4, -1, True, 2.0])
def test_invalid_student_level_is_data_error(engine: EmployabilityEngine, bad_level: Any) -> None:
    skills = (StudentSkill("python", bad_level, "CV"),)
    with pytest.raises(InvalidDataError):
        engine.compute(make_input(B, student_skills=skills))


def test_invalid_level_on_non_required_skill_is_still_data_error(engine: EmployabilityEngine) -> None:
    inp = make_input(B)
    skills = (*inp.student_skills, StudentSkill("react", 9, "CV"))
    with pytest.raises(InvalidDataError):
        engine.compute(make_input(B, student_skills=skills))


def test_unknown_source_is_data_error(engine: EmployabilityEngine) -> None:
    with pytest.raises(InvalidDataError):
        engine.compute(make_input(B, student_skills=(StudentSkill("python", 2, "SELF"),)))


@pytest.mark.parametrize("bad_cv", [101, -1, 65.5])
def test_invalid_cv_score_is_data_error(engine: EmployabilityEngine, bad_cv: Any) -> None:
    with pytest.raises(InvalidDataError):
        engine.compute(make_input(B, cv_score=bad_cv))


@pytest.mark.parametrize(
    "req",
    [
        Requirement("python", "must_have", 0),
        Requirement("python", "must_have", 4),
        Requirement("python", "critical", 2),
    ],
)
def test_invalid_requirement_is_data_error(engine: EmployabilityEngine, req: Requirement) -> None:
    track = Track("backend", "Backend Development", True, (req,))
    with pytest.raises(InvalidDataError):
        engine.compute(make_input(B, track=track))


def test_duplicate_requirement_is_data_error(engine: EmployabilityEngine) -> None:
    reqs = (Requirement("python", "must_have", 2), Requirement("python", "should_have", 2))
    with pytest.raises(InvalidDataError):
        engine.compute(make_input(B, track=Track("backend", "Backend Development", True, reqs)))


def test_unknown_difficulty_is_data_error(engine: EmployabilityEngine) -> None:
    attempt = AssessmentAttempt("backend", (AssessmentItem("q", "expert", True),))
    with pytest.raises(InvalidDataError):
        engine.compute(make_input(B, assessment=attempt))


def test_empty_completed_attempt_is_data_error_O1(engine: EmployabilityEngine) -> None:
    # Spec silent (O-1): max_points = 0 → refuse instead of inventing a score.
    with pytest.raises(InvalidDataError):
        engine.compute(make_input(B, assessment=AssessmentAttempt("backend", ())))


# ---------------------------------------------------------------- demand


def test_full_demand_table_is_used_and_labelled(engine: EmployabilityEngine) -> None:
    track = load_track(TAXONOMY, "backend")
    assert track is not None
    table = DemandTable("job_postings_2026_12", {r.skill_code: 0.5 for r in track.requirements})
    r = engine.compute(make_input(B, skill_demand=table))
    assert r.demand_source == "job_postings_2026_12"
    # uniform demand → role_fit equals the unweighted mean coverage
    mean_cov = 100 * sum(u.coverage for u in r.units) / len(r.units)
    assert r.raw.role_fit == pytest.approx(mean_cov)


def test_partial_demand_table_is_data_error_O2(engine: EmployabilityEngine) -> None:
    with pytest.raises(InvalidDataError):
        engine.compute(make_input(B, skill_demand=DemandTable("x", {"python": 0.9})))


def test_all_zero_demand_is_data_error(engine: EmployabilityEngine) -> None:
    track = load_track(TAXONOMY, "backend")
    assert track is not None
    table = DemandTable("x", {r.skill_code: 0.0 for r in track.requirements})
    with pytest.raises(InvalidDataError):
        engine.compute(make_input(B, skill_demand=table))


def test_default_demand_source(engine: EmployabilityEngine) -> None:
    assert engine.compute(make_input(B)).demand_source == "default"


# ---------------------------------------------------------------- all five seed tracks


@pytest.mark.parametrize("track_id", ["backend", "frontend", "data_ai", "mobile", "devops_cloud"])
def test_every_seed_track_computes(engine: EmployabilityEngine, track_id: str) -> None:
    track = load_track(TAXONOMY, track_id)
    assert track is not None
    case = {
        "track_id": track_id,
        "cv_score": 50,
        "assessment": {"easy": [2, 4], "medium": [2, 4], "hard": [1, 2]},
        "skills": {track.requirements[0].skill_code: 1},
    }
    r = engine.compute(make_input(case))
    assert 0 <= r.employability_score <= 100
