"""Precondition checks in the exact order of spec §1.2, with the §5.4 bodies.

Steps 1–3 stop immediately. Steps 4–6 (assessment, CV, skill data — D-C10) collect every missing prerequisite in
``details.missing_prerequisites`` and report the code of the first one.
"""

from __future__ import annotations

from typing import Any

from .errors import ReadinessError
from .models import ReadinessInput

# step -> (code, next_step, message) for the aggregated steps 4–6 (§5.4)
_AGGREGATED = {
    "cv": (
        "NO_CV_SCORE",
        "upload_cv",
        "Upload your CV so we can analyze it — your Employability Score appears after that.",
    ),
    "assessment": (
        "NO_ASSESSMENT",
        "start_assessment",
        "Complete the diagnostic assessment for this track to see your Employability Score.",
    ),
    "skill_data": (
        "NO_SKILL_DATA",
        "retry_later",
        "We don't have any skill data for you yet. This usually updates shortly after "
        "your CV and assessment are processed.",
    ),
}


def check_preconditions(inp: ReadinessInput) -> None:
    """Raise the first ReadinessError, or return None when the score can be computed."""
    # 1. no track (Not sure yet)
    if inp.track_id is None:
        raise ReadinessError(
            409,
            "TRACK_SELECTION_REQUIRED",
            "Pick a track first — or keep exploring. Your Employability Score is calculated for a specific track.",
            {"missing_prerequisites": ["track"], "next_step": "choose_or_explore_track"},
        )
    # 2. unknown track
    if inp.track is None:
        raise ReadinessError(404, "TRACK_NOT_FOUND", "This track doesn't exist.", {"track_id": inp.track_id})
    # 3. track without requirements, or inactive
    if not inp.track.is_active or len(inp.track.requirements) == 0:
        raise ReadinessError(
            409,
            "TRACK_NOT_SUPPORTED",
            "Employability Scores aren't available for this track yet. You can still use your roadmap and mentor.",
            {"track_id": inp.track_id, "next_step": "choose_or_explore_track"},
        )
    # 4–6. aggregated prerequisites, in the backend's order (D-C10, T-5): assessment, CV, skill data
    missing: list[str] = []
    if inp.assessment is None or inp.assessment.track_id != inp.track_id:
        missing.append("assessment")  # includes an attempt for another track (E8)
    if inp.cv_score is None:
        missing.append("cv")
    if len(inp.student_skills) == 0:
        missing.append("skill_data")
    if missing:
        code, next_step, message = _AGGREGATED[missing[0]]
        details: dict[str, Any] = {
            "track_id": inp.track_id,
            "missing_prerequisites": missing,
            "next_step": next_step,
        }
        raise ReadinessError(409, code, message, details)
