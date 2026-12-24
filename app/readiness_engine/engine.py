"""EmployabilityEngine — pure computation (no DB, no web framework)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone

from . import ranking, scoring, validation
from .assessment import assessment_score
from .config import DEFAULT_DEMAND_SOURCE, GENERAL_SOURCE
from .errors import InvalidDataError
from .models import RawScores, ReadinessInput, ReadinessResult
from .preconditions import check_preconditions
from .rounding import half_up_int
from .units import build_units, effective_levels


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EmployabilityEngine:
    """Computes the readiness score from already-fetched data.

    Raises ``ReadinessError`` for documented precondition failures and
    ``InvalidDataError`` for contract violations in stored data.
    """

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        if GENERAL_SOURCE != "rule_based":
            # general_ml is not deployed (spec §6; SUP-1/2/3).
            raise NotImplementedError("only GENERAL_SOURCE='rule_based' is implemented")
        self._clock = clock or _utc_now

    def compute(self, inp: ReadinessInput) -> ReadinessResult:
        check_preconditions(inp)
        # Narrowed by the preconditions above.
        assert inp.track is not None and inp.track_id is not None
        assert inp.cv_score is not None and inp.assessment is not None

        track = inp.track
        validation.validate_requirements(track.requirements)
        validation.validate_student_skills(inp.student_skills)
        validation.validate_cv_score(inp.cv_score)
        validation.validate_assessment(inp.assessment)
        if inp.skill_demand is not None:
            validation.validate_demand(inp.skill_demand, [r.skill_code for r in track.requirements])
        for r in track.requirements:
            if r.skill_code not in inp.skill_names:
                raise InvalidDataError(f"required skill {r.skill_code!r} missing from catalog")

        levels, warnings = effective_levels(inp.student_skills, inp.skill_names)
        units = build_units(track.requirements, levels, inp.skill_demand)

        sc = scoring.skill_coverage(units)
        asc = assessment_score(inp.assessment)
        gen = scoring.general_rule_based(sc, inp.cv_score, asc)
        rf = scoring.role_fit(units)
        fin = scoring.final_raw(gen, rf)

        strong = ranking.strengths(units, inp.skill_names)
        gaps = ranking.skill_gaps(units, inp.skill_names)

        return ReadinessResult(
            track_id=inp.track_id,
            track_name=track.name,
            cv_score=inp.cv_score,
            raw=RawScores(skill_coverage=sc, assessment_score=asc, general=gen, role_fit=rf, final=fin),
            employability_score=half_up_int(fin),
            units=tuple(units),
            strengths=tuple(strong),
            skill_gaps=tuple(gaps),
            next_action=ranking.next_action(gaps, track.name),
            explanation=ranking.explanation(track.name, strong, gaps),
            demand_source=inp.skill_demand.source if inp.skill_demand else DEFAULT_DEMAND_SOURCE,
            generated_at=self._clock(),
            warnings=tuple(warnings),
            cv_source=inp.cv_source,
        )
