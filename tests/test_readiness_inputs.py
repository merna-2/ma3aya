"""Row → engine-input mapping. Runs without FastAPI or a database.

Rows mimic the backend tables (same attribute names as app/models.py). The
requirements come from Aya's CSV exactly as migration 0005 seeds them.
"""

import csv
from pathlib import Path
from types import SimpleNamespace as Row

import pytest

from app.readiness_engine import (
    EmployabilityEngine,
    InvalidDataError,
    ReadinessInput,
    Track,
    get_readiness,
)
from app.readiness_inputs import (
    assessment_from_results,
    cv_score_from_analyses,
    cv_skills_from_rows,
    cv_source_from_analyses,
    demand_from_rows,
    requirements_from_rows,
    student_skills_from_rows,
)

DATA = Path(__file__).resolve().parents[1] / "migrations/data/0005_aya_taxonomy"


def rows(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def requirement_rows(career):
    """As migration 0005 writes them, plus one legacy row (catalog_position NULL)."""
    seeded = [
        Row(skill_id=r["skill_code"], requirement_type=r["requirement_type"], required_level=int(r["target_level"]),
            alternative_group=r["alternative_group"] or None, catalog_position=i)
        for i, r in enumerate(rows("career_required_skills.csv")) if r["career_code"] == career
    ]
    legacy = Row(skill_id="containers", requirement_type=None, required_level=2, alternative_group=None,
                 catalog_position=None)
    return list(reversed(seeded)) + [legacy]  # order must come from catalog_position


def results(spec):
    """{'easy': [correct, total], ...} → assessment_question_results rows."""
    level = {"easy": 1, "medium": 2, "hard": 3}
    out = []
    for difficulty, (correct, total) in spec.items():
        for i in range(total):
            out.append(Row(question_id=f"q-{difficulty}-{i}", question_level=level[difficulty], is_correct=i < correct))
    return out


NAMES = {r["skill_code"]: r["name"] for r in rows("skills.csv")}


# ---------------------------------------------------------------- mapping


def test_requirements_use_current_catalog_in_catalog_order():
    reqs = requirements_from_rows(requirement_rows("backend"))
    csv_order = [r["skill_code"] for r in rows("career_required_skills.csv") if r["career_code"] == "backend"]
    assert [r.skill_code for r in reqs] == csv_order  # legacy row dropped, order restored
    assert len(reqs) == 20


def test_assessment_maps_question_level_to_difficulty():
    attempt = assessment_from_results("backend", results({"easy": [1, 1], "medium": [0, 1], "hard": [1, 1]}))
    assert sorted(i.difficulty for i in attempt.items) == ["easy", "hard", "medium"]
    assert attempt.track_id == "backend"


def test_unknown_question_level_is_a_data_error():
    with pytest.raises(InvalidDataError):
        assessment_from_results("backend", [Row(question_id="q", question_level=4, is_correct=True)])


def test_skills_use_assessment_and_cv_never_roadmap():
    db_rows = [
        Row(skill_id="python", level=3, assessment_level=1, roadmap_level=3),
        Row(skill_id="git", level=2, assessment_level=0, roadmap_level=2),
    ]
    cv_rows = [Row(skill_id="git", cv_level=2)]  # cv_skills of the latest analysis (S4 / D13)
    skills = student_skills_from_rows(db_rows) + cv_skills_from_rows(cv_rows)
    got = {(s.skill_code, s.source): s.level for s in skills}
    assert got == {("python", "ASSESSMENT"): 1, ("git", "ASSESSMENT"): 0, ("git", "CV"): 2}


def test_demand_all_null_means_default():
    assert demand_from_rows([Row(skill_id="python", demand_score=None, source="default")]) is None


def test_demand_partly_filled_is_a_data_error():
    with pytest.raises(InvalidDataError):
        demand_from_rows([Row(skill_id="python", demand_score=0.8, source="jobs"),
                          Row(skill_id="git", demand_score=None, source="default")])


def test_demand_filled_is_passed_with_its_source():
    table = demand_from_rows([Row(skill_id="python", demand_score=0.8, source="jobs_2026_12"),
                              Row(skill_id="git", demand_score=0.5, source="jobs_2026_12")])
    assert table.source == "jobs_2026_12" and table.values == {"python": 0.8, "git": 0.5}


# ---------------------------------------------------------------- end to end on backend-shaped rows


def make_input(cv_score):
    """Spec Example B: CV 65, assessment 9/18, backend."""
    levels = {"python": 2, "git": 2, "sql": 2, "rest_api": 2, "http_web": 1, "oop": 2,
              "fastapi": 1, "db_design": 1, "linux_cli": 1, "dsa": 1}
    skill_rows = [Row(skill_id=k, level=v, assessment_level=v, roadmap_level=0) for k, v in levels.items()]
    skill_rows.append(Row(skill_id="auth_jwt", level=2, assessment_level=0, roadmap_level=2))  # roadmap only
    return ReadinessInput(
        track_id="backend",
        track=Track("backend", "Backend Development", True, requirements_from_rows(requirement_rows("backend"))),
        cv_score=cv_score,
        assessment=assessment_from_results("backend", results({"easy": [3, 4], "medium": [3, 4], "hard": [0, 2]})),
        student_skills=student_skills_from_rows(skill_rows),
        skill_names=NAMES,
        skill_demand=demand_from_rows(
            [Row(skill_id=r.skill_code, demand_score=None, source="default")
             for r in requirements_from_rows(requirement_rows("backend"))]),
    )


def test_example_b_through_backend_rows_scores_52():
    out = get_readiness(EmployabilityEngine(), make_input(65), lambda: None)
    assert out.http_status == 200
    data = out.body["data"]
    assert data["employability_score"]["display_text"] == "Employability Score: 52/100"
    assert data["components"] == {"general_employability": 53.1, "skill_coverage": 46.6, "cv_score": 65,
                                  "assessment_score": 50.0, "role_fit": 48.0}
    # auth_jwt reached its target only through the roadmap: still the top gap (Q9)
    assert data["next_action"]["skill_code"] == "auth_jwt"


def test_without_cv_score_the_student_is_sent_to_upload():
    out = get_readiness(EmployabilityEngine(), make_input(None), lambda: None)
    assert out.http_status == 409
    error = out.body["error"]
    assert error["code"] == "NO_CV_SCORE"
    # U-2..U-4: prerequisite names, track_id included; the route passes these details through unchanged
    assert error["details"] == {"track_id": "backend", "missing_prerequisites": ["cv"], "next_step": "upload_cv"}


# ---------------------------------------------------------------- CV score (D-C12 / N1)


def analysis(i, finished, score):
    return Row(id=i, finished_at=finished, overall_score=score)


def test_cv_score_is_the_latest_analysis_with_a_score():
    rows = [analysis(1, "2026-12-01", 60), analysis(2, "2026-12-10", 72), analysis(3, "2026-12-05", 80)]
    assert cv_score_from_analyses(rows) == 72


def test_partial_or_failed_analysis_never_replaces_the_last_valid_score():
    rows = [analysis(1, "2026-12-01", 65), analysis(2, "2026-12-12", None)]  # newest = partial / failed
    assert cv_score_from_analyses(rows) == 65


def test_no_scored_analysis_means_no_cv_score():
    assert cv_score_from_analyses([]) is None
    assert cv_score_from_analyses([analysis(1, "2026-12-01", None)]) is None

def test_invalid_response_data_returns_internal_error(monkeypatch):
    import app.readiness_engine.response as response_module

    def invalid_body(_result):
        raise InvalidDataError("generated_at must be timezone-aware")

    monkeypatch.setattr(response_module, "success_body", invalid_body)

    out = get_readiness(EmployabilityEngine(), make_input(65), lambda: None)

    assert out.http_status == 500
    assert out.body["success"] is False
    assert out.body["error"]["code"] == "INTERNAL_ERROR"
    assert "generated_at" not in str(out.body)


def test_ties_on_time_break_by_id():
    rows = [analysis(4, "2026-12-01", 50), analysis(9, "2026-12-01", 70)]
    assert cv_score_from_analyses(rows) == 70


@pytest.mark.parametrize("bad", [101, -1, 65.5, True])
def test_out_of_range_score_is_a_data_error(bad):
    with pytest.raises(InvalidDataError):
        cv_score_from_analyses([analysis(1, "2026-12-01", bad)])


def test_cv_source_is_the_same_analysis_as_the_score():
    rows = [analysis(1, "2026-12-01", 65), analysis(2, "2026-12-12", None)]
    source = cv_source_from_analyses(rows)
    assert (source.cv_id, source.analyzed_at) == (1, "2026-12-01")
    assert cv_source_from_analyses([analysis(3, "2026-12-01", None)]) is None

