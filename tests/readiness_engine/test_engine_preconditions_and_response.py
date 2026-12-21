"""Preconditions (spec §1.2), error bodies (§5.4 — compared to the spec's own
JSON blocks), success body (§5.2), stale fallback (§5.3), wording (§4.1)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any

import pytest
from engine_helpers import ROOT, TAXONOMY, attempt_from_spec, load_fixtures, make_input

from app.readiness_engine import (
    CvSource,
    EmployabilityEngine,
    InvalidDataError,
    ReadinessError,
    ReadinessInput,
    Track,
    get_readiness,
    success_body,
)
from app.readiness_engine import scoring as scoring_mod
from app.readiness_engine.bias import BIAS_STATEMENT_TEXT
from app.readiness_engine.taxonomy_csv import load_skill_names

SPEC_TEXT = (ROOT / "docs" / "readiness" / "readiness_spec.md").read_text(encoding="utf-8")
BLOCKS = [json.loads(b) for b in re.findall(r"```json\n(.*?)```", SPEC_TEXT, re.S)]
(SPEC_SUCCESS, SPEC_NO_ASSESS, SPEC_NO_CV, SPEC_NO_TRACK, SPEC_NO_SKILLS, SPEC_404, SPEC_UNSUPPORTED, SPEC_503) = (
    BLOCKS[1:9]
)

FIX = load_fixtures()
CASES = {c["id"]: c for c in FIX["cases"]}
B, C = CASES["B_backend_medium"], CASES["C_backend_beginner"]
NAMES = load_skill_names(TAXONOMY)


def _no_prev() -> None:
    return None


def _outcome(engine: EmployabilityEngine, inp: ReadinessInput) -> tuple[int, dict[str, Any]]:
    out = get_readiness(engine, inp, _no_prev)
    return out.http_status, out.body


# ---------------------------------------------------------------- spec blocks sanity


def test_spec_blocks_are_the_expected_ones() -> None:
    assert SPEC_SUCCESS["success"] is True
    codes = [b["error"]["code"] for b in BLOCKS[2:9]]
    assert codes == [
        "NO_ASSESSMENT",
        "NO_CV_SCORE",
        "TRACK_SELECTION_REQUIRED",
        "NO_SKILL_DATA",
        "TRACK_NOT_FOUND",
        "TRACK_NOT_SUPPORTED",
        "READINESS_UNAVAILABLE",
    ]


# ---------------------------------------------------------------- §3.1 error_cases E1–E8


def _error_case_input(ec: dict[str, Any]) -> ReadinessInput:
    eid = ec["id"]
    if eid == "E1_no_track":
        return make_input(B, track_id=None, track=None)
    if eid == "E2_unknown_track":
        return make_input(B, track_id="quantum", track=None)
    if eid == "E3_track_no_reqs":
        return make_input(B, track_id="ui_ux_engineering", track=Track("ui_ux_engineering", "UI/UX", True, ()))
    base = CASES[ec["base"]]
    over: dict[str, Any] = {}
    if "cv_score" in ec:
        over["cv_score"] = ec["cv_score"]
    if "assessment" in ec:
        over["assessment"] = ec["assessment"]
    if "skills" in ec:
        over["student_skills"] = ()
    if "assessment_track" in ec:
        over["assessment"] = attempt_from_spec(ec["assessment_track"], base["assessment"])
    return make_input(base, **over)


@pytest.mark.parametrize("ec", FIX["error_cases"], ids=[e["id"] for e in FIX["error_cases"]])
def test_error_cases(engine: EmployabilityEngine, ec: dict[str, Any]) -> None:
    with pytest.raises(ReadinessError) as exc:
        engine.compute(_error_case_input(ec))
    err = exc.value
    assert err.http_status == ec["expect"]["http"]
    assert err.code == ec["expect"]["code"]
    if "missing" in ec["expect"]:
        assert err.details["missing_prerequisites"] == ec["expect"]["missing"]


def test_order_track_checked_before_cv(engine: EmployabilityEngine) -> None:
    with pytest.raises(ReadinessError) as exc:
        engine.compute(make_input(B, track_id=None, track=None, cv_score=None, assessment=None))
    assert exc.value.code == "TRACK_SELECTION_REQUIRED"


def test_inactive_track_not_supported(engine: EmployabilityEngine) -> None:
    inp = make_input(B)
    assert inp.track is not None
    inactive = Track(inp.track.career_code, inp.track.name, False, inp.track.requirements)
    with pytest.raises(ReadinessError) as exc:
        engine.compute(make_input(B, track=inactive))
    assert (exc.value.http_status, exc.value.code) == (409, "TRACK_NOT_SUPPORTED")


def test_all_three_missing_aggregated(engine: EmployabilityEngine) -> None:
    with pytest.raises(ReadinessError) as exc:
        engine.compute(make_input(B, cv_score=None, assessment=None, student_skills=()))
    assert exc.value.code == "NO_ASSESSMENT"  # D-C10: assessment before CV
    assert exc.value.details["missing_prerequisites"] == ["assessment", "cv", "skill_data"]


# ---------------------------------------------------------------- §5.4 bodies, compared to the spec JSON


def test_body_no_assessment_matches_spec(engine: EmployabilityEngine) -> None:
    assert _outcome(engine, make_input(C, assessment=None)) == (409, SPEC_NO_ASSESS)


def test_body_no_cv_matches_spec(engine: EmployabilityEngine) -> None:
    assert _outcome(engine, make_input(B, cv_score=None)) == (409, SPEC_NO_CV)


def test_body_no_track_matches_spec(engine: EmployabilityEngine) -> None:
    assert _outcome(engine, make_input(B, track_id=None, track=None)) == (409, SPEC_NO_TRACK)


def test_body_no_skill_data_matches_spec(engine: EmployabilityEngine) -> None:
    assert _outcome(engine, make_input(B, student_skills=())) == (409, SPEC_NO_SKILLS)


def test_body_track_not_found_matches_spec(engine: EmployabilityEngine) -> None:
    assert _outcome(engine, make_input(B, track_id="quantum", track=None)) == (404, SPEC_404)


def test_body_track_not_supported_matches_spec(engine: EmployabilityEngine) -> None:
    track = Track("ui_ux_engineering", "UI/UX Engineering", True, ())
    assert _outcome(engine, make_input(B, track_id="ui_ux_engineering", track=track)) == (409, SPEC_UNSUPPORTED)


# ---------------------------------------------------------------- §5.2 success body


def _strip_placeholders(obj: Any) -> Any:
    """The spec example uses '…' for names it doesn't spell out."""
    if isinstance(obj, dict):
        return {k: _strip_placeholders(v) for k, v in obj.items() if v != "…"}
    if isinstance(obj, list):
        return [_strip_placeholders(v) for v in obj]
    return obj


CV_SOURCE_B = CvSource(482, datetime(2026, 12, 11, 18, 20, tzinfo=timezone.utc))  # spec §5.2 example


def test_success_body_matches_spec_example_B(engine: EmployabilityEngine) -> None:
    status, body = _outcome(engine, make_input(B, cv_source=CV_SOURCE_B))
    assert status == 200
    data, spec = body["data"], SPEC_SUCCESS["data"]
    assert body["success"] is True
    assert set(data) == set(spec)  # same field set as §5.2
    for key in (
        "track_id",
        "track_name",
        "employability_score",
        "score_type",
        "components",
        "cv_source",
        "general_model",
        "role_fit_method",
        "demand_source",
        "strengths",
        "is_stale",
        "formula_version",
        "generated_at",
    ):
        assert data[key] == spec[key], key
    # skill_gaps: spec spells out names for the first two only ('…' elsewhere)
    for got, exp in zip(data["skill_gaps"], spec["skill_gaps"], strict=True):
        exp_clean = _strip_placeholders(exp)
        assert {k: got[k] for k in exp_clean} == exp_clean
    assert data["skill_gaps"][2]["skill_name"] == NAMES["orm"]
    # next_action: structured fields equal; message wording see test below
    na_spec = {k: v for k, v in spec["next_action"].items() if k != "message"}
    assert {k: data["next_action"][k] for k in na_spec} == na_spec
    assert data["bias_fairness_statement"]["version"] == spec["bias_fairness_statement"]["version"]
    assert data["bias_fairness_statement"]["text"] == BIAS_STATEMENT_TEXT


def test_bias_statement_text_is_verbatim_from_spec() -> None:
    m = re.search(r"\*\*English \(canonical\):\*\*\n> (.+?)\n", SPEC_TEXT)
    assert m is not None
    assert BIAS_STATEMENT_TEXT == m.group(1)


def test_score_label_and_ml_status(engine: EmployabilityEngine) -> None:
    data = success_body(engine.compute(make_input(B)))["data"]
    assert data["employability_score"]["display_text"] == "Employability Score: 52/100"
    assert data["score_type"] == "rule_based"
    assert data["general_model"] == {"method": "rule_based", "ml_component": "not_deployed"}


@pytest.mark.parametrize("case_id", list(CASES))
def test_no_probability_wording_in_generated_text(engine: EmployabilityEngine, case_id: str) -> None:
    data = success_body(engine.compute(make_input(CASES[case_id])))["data"]
    texts = [data["employability_score"]["display_text"], data["explanation"], data["next_action"]["message"]]
    for t in texts:
        low = t.lower()
        for banned in ("probability", "chance", "likely to be hired", "guarantee", "%"):
            assert banned not in low, (banned, t)


def test_maintain_next_action_body(engine: EmployabilityEngine) -> None:
    inp = make_input(B)
    assert inp.track is not None
    full = {r.skill_code: r.target_level for r in inp.track.requirements}
    data = success_body(engine.compute(make_input({**B, "skills": full})))["data"]
    assert data["next_action"]["type"] == "maintain" and set(data["next_action"]) == {"type", "message"}
    assert data["skill_gaps"] == []


def _all_keys(obj: Any) -> set[str]:
    if isinstance(obj, dict):
        return set(obj) | {k for v in obj.values() for k in _all_keys(v)}
    if isinstance(obj, list):
        return {k for v in obj for k in _all_keys(v)}
    return set()


def test_internal_fields_not_exposed(engine: EmployabilityEngine) -> None:
    keys = _all_keys(success_body(engine.compute(make_input(B))))
    for leaked in ("unit_key", "weight", "demand", "warnings", "units", "raw", "requirement_weights"):
        assert leaked not in keys


# ---------------------------------------------------------------- §5.3 stale fallback / 503 / 500


def _boom(*_a: Any, **_k: Any) -> float:
    raise RuntimeError("dependency down")


def test_stale_fallback_returns_previous_with_flag(engine: EmployabilityEngine, monkeypatch: Any) -> None:
    previous = success_body(engine.compute(make_input(B)))
    monkeypatch.setattr(scoring_mod, "role_fit", _boom)
    out = get_readiness(engine, make_input(B), lambda: previous)
    assert out.http_status == 200
    assert out.body["data"]["is_stale"] is True
    assert out.body["data"]["generated_at"] == previous["data"]["generated_at"]
    assert previous["data"]["is_stale"] is False  # stored copy not mutated


def test_no_previous_gives_503_matching_spec(engine: EmployabilityEngine, monkeypatch: Any) -> None:
    monkeypatch.setattr(scoring_mod, "role_fit", _boom)
    out = get_readiness(engine, make_input(B), _no_prev)
    assert (out.http_status, out.body) == (503, SPEC_503)


def test_precondition_failure_never_uses_stale(engine: EmployabilityEngine) -> None:
    called: list[bool] = []

    def prev() -> dict[str, Any]:
        called.append(True)
        return {}

    out = get_readiness(engine, make_input(B, assessment=None), prev)
    assert out.http_status == 409 and called == []


def test_data_error_gives_500_without_details(engine: EmployabilityEngine) -> None:
    from app.readiness_engine import StudentSkill

    called: list[bool] = []
    out = get_readiness(
        engine,
        make_input(B, student_skills=(StudentSkill("python", 7, "CV"),)),
        lambda: called.append(True) or None,  # type: ignore[func-returns-value]
    )
    assert out.http_status == 500
    assert out.body == {
        "success": False,
        "error": {"code": "INTERNAL_ERROR", "message": "Something went wrong on our side.", "details": {}},
    }
    assert called == []


def test_cv_source_is_null_when_the_backend_does_not_send_it(engine: EmployabilityEngine) -> None:
    assert success_body(engine.compute(make_input(B)))["data"]["cv_source"] is None


def test_cv_source_needs_a_timezone(engine: EmployabilityEngine) -> None:
    naive = CvSource(17, datetime(2026, 12, 10, 14, 5))
    with pytest.raises(InvalidDataError):
        success_body(engine.compute(make_input(B, cv_source=naive)))

