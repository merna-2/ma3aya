"""Data-contract checks. Violations raise InvalidDataError (→ 500); nothing
is clamped or silently repaired (spec §1.1)."""

from __future__ import annotations

from collections.abc import Sequence

from .config import (
    DIFFICULTY_POINTS,
    MAX_LEVEL,
    MAX_TARGET_LEVEL,
    MIN_LEVEL,
    MIN_TARGET_LEVEL,
    REQUIREMENT_WEIGHTS,
    SKILL_SOURCES,
)
from .errors import InvalidDataError
from .models import AssessmentAttempt, DemandTable, Requirement, StudentSkill


def _is_int(value: object) -> bool:
    # bool is a subclass of int; a True/False level is a data error.
    return isinstance(value, int) and not isinstance(value, bool)


def validate_requirements(requirements: Sequence[Requirement]) -> None:
    seen: set[str] = set()
    for r in requirements:
        if r.requirement_type not in REQUIREMENT_WEIGHTS:
            raise InvalidDataError(f"unknown requirement_type {r.requirement_type!r} for {r.skill_code!r}")
        if not _is_int(r.target_level) or not MIN_TARGET_LEVEL <= r.target_level <= MAX_TARGET_LEVEL:
            raise InvalidDataError(f"target_level {r.target_level!r} out of 1..3 for {r.skill_code!r}")
        if r.skill_code in seen:
            raise InvalidDataError(f"duplicate requirement for {r.skill_code!r}")
        seen.add(r.skill_code)


def validate_student_skills(skills: Sequence[StudentSkill]) -> None:
    for s in skills:
        if not _is_int(s.level) or not MIN_LEVEL <= s.level <= MAX_LEVEL:
            raise InvalidDataError(f"level {s.level!r} out of 0..3 for {s.skill_code!r}")
        if s.source not in SKILL_SOURCES:
            raise InvalidDataError(f"unknown skill source {s.source!r} for {s.skill_code!r}")


def validate_cv_score(cv_score: int) -> None:
    if not _is_int(cv_score) or not 0 <= cv_score <= 100:
        raise InvalidDataError(f"cv_score {cv_score!r} out of 0..100")


def validate_assessment(attempt: AssessmentAttempt) -> None:
    if len(attempt.items) == 0:
        # Spec silent (open item O-1): a completed attempt with no questions
        # has max_points = 0. Refuse rather than invent a score.
        raise InvalidDataError("completed assessment attempt has no questions")
    for item in attempt.items:
        if item.difficulty not in DIFFICULTY_POINTS:
            raise InvalidDataError(f"unknown difficulty {item.difficulty!r} for {item.question_code!r}")
        if not isinstance(item.is_correct, bool):
            raise InvalidDataError(f"is_correct must be bool for {item.question_code!r}")


def validate_demand(demand: DemandTable, required_skills: Sequence[str]) -> None:
    # Spec silent on partial demand tables (open item O-2): require full
    # coverage of the track's skills instead of mixing in defaults.
    missing = [s for s in required_skills if s not in demand.values]
    if missing:
        raise InvalidDataError(f"demand missing for required skills: {sorted(missing)}")
    for code in required_skills:
        v = demand.values[code]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0.0 <= float(v) <= 1.0:
            raise InvalidDataError(f"demand {v!r} out of 0..1 for {code!r}")
