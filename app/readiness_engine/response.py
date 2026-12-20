"""HTTP-shaped responses (spec §5) — framework-agnostic.

``ReadinessOutcome`` is (status, body); the FastAPI route (Phase 5, blocked on
Q5) only has to return it. The success envelope ``{success, data}`` is
pending Mayada's confirmation (Q5).
"""

from __future__ import annotations

import copy
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from .bias import bias_statement
from .config import (
    COMPONENT_DECIMALS,
    COVERAGE_DECIMALS,
    FORMULA_VERSION,
    ML_COMPONENT_STATUS,
    ROLE_FIT_METHOD,
    SCORE_TYPE,
)
from .engine import EmployabilityEngine
from .errors import InvalidDataError, ReadinessError
from .models import ReadinessInput, ReadinessResult, SkillItem
from .rounding import half_up

log = logging.getLogger(__name__)

Body = dict[str, Any]


@dataclass(frozen=True)
class ReadinessOutcome:
    http_status: int
    body: Body


def _c(v: float) -> float:
    return half_up(v, COMPONENT_DECIMALS)


def _strength(s: SkillItem) -> Body:
    return {
        "skill_code": s.skill_code,
        "skill_name": s.skill_name,
        "alternative_group": s.alternative_group,
        "current_level": s.current_level,
        "target_level": s.target_level,
        "coverage": half_up(s.coverage, COVERAGE_DECIMALS),
    }


def _gap(s: SkillItem) -> Body:
    return {
        "skill_code": s.skill_code,
        "skill_name": s.skill_name,
        "requirement_type": s.requirement_type,
        "alternative_group": s.alternative_group,
        "current_level": s.current_level,
        "target_level": s.target_level,
        "coverage": half_up(s.coverage, COVERAGE_DECIMALS),
    }


def _generated_at(r: ReadinessResult) -> str:
    """ISO-8601 UTC with 'Z' (spec §5.2). Naive datetimes are rejected."""
    return _utc(r.generated_at, "generated_at")


def _utc(dt: datetime, name: str) -> str:
    if dt.tzinfo is None:
        raise InvalidDataError(f"{name} must be timezone-aware")
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _cv_source(r: ReadinessResult) -> Body | None:
    if r.cv_source is None:
        return None
    return {"cv_id": r.cv_source.cv_id, "analyzed_at": _utc(r.cv_source.analyzed_at, "cv_source.analyzed_at")}


def success_body(r: ReadinessResult, *, is_stale: bool = False) -> Body:
    na = r.next_action
    next_action: Body = {"type": na.type, "message": na.message}
    if na.skill is not None:
        next_action = {
            "type": na.type,
            "skill_code": na.skill.skill_code,
            "skill_name": na.skill.skill_name,
            "current_level": na.skill.current_level,
            "target_level": na.skill.target_level,
            "message": na.message,
        }
    return {
        "success": True,
        "data": {
            "track_id": r.track_id,
            "track_name": r.track_name,
            "employability_score": {
                "value": r.employability_score,
                "max": 100,
                "display_text": f"Employability Score: {r.employability_score}/100",
            },
            "score_type": SCORE_TYPE,
            "components": {
                "general_employability": _c(r.raw.general),
                "skill_coverage": _c(r.raw.skill_coverage),
                "cv_score": r.cv_score,
                "assessment_score": _c(r.raw.assessment_score),
                "role_fit": _c(r.raw.role_fit),
            },
            "cv_source": _cv_source(r),
            "general_model": {"method": SCORE_TYPE, "ml_component": ML_COMPONENT_STATUS},
            "role_fit_method": ROLE_FIT_METHOD,
            "demand_source": r.demand_source,
            "explanation": r.explanation,
            "strengths": [_strength(s) for s in r.strengths],
            "skill_gaps": [_gap(g) for g in r.skill_gaps],
            "next_action": next_action,
            "bias_fairness_statement": bias_statement(),
            "is_stale": is_stale,
            "formula_version": FORMULA_VERSION,
            "generated_at": _generated_at(r),
        },
    }


def error_body(code: str, message: str, details: Body | None = None) -> Body:
    return {"success": False, "error": {"code": code, "message": message, "details": details or {}}}


def stale_body(previous: Body) -> Body:
    """Previous stored success body, re-served with is_stale=true and its
    original generated_at (spec §5.3)."""
    body = copy.deepcopy(previous)
    body["data"]["is_stale"] = True
    return body


UNAVAILABLE = ReadinessOutcome(
    503,
    error_body(
        "READINESS_UNAVAILABLE",
        "We couldn't calculate your score right now. Please try again in a few minutes.",
    ),
)
INTERNAL = ReadinessOutcome(500, error_body("INTERNAL_ERROR", "Something went wrong on our side."))


def get_readiness(
    engine: EmployabilityEngine,
    inp: ReadinessInput,
    load_previous: Callable[[], Body | None],
) -> ReadinessOutcome:
    """Service-level flow: preconditions → compute → envelope, with §5.3 fallback.

    ``load_previous`` must return the last stored success body for the SAME
    student and SAME track, or None. It is only called after all
    preconditions passed and the computation itself failed.
    """
    try:
        result = engine.compute(inp)
    except ReadinessError as e:
        return ReadinessOutcome(e.http_status, error_body(e.code, e.message, e.details))
    except InvalidDataError:
        # §1.1: data errors are bugs → 500, no internal details exposed.
        log.exception("readiness data contract violation")
        return INTERNAL
    except Exception:
        log.exception("readiness computation failed")
        previous = load_previous()
        if previous is None:
            return UNAVAILABLE
        return ReadinessOutcome(200, stale_body(previous))
    try:
        body = success_body(result)
    except InvalidDataError:
        # Same rule for fields only needed to build the body (generated_at, cv_source): 500, never a crash.
        log.exception("readiness response contract violation")
        return INTERNAL
    return ReadinessOutcome(200, body)
