from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.auth import CurrentStudent
from app.database import DB
from app.errors import APIError, ErrorDetail, ErrorResponse, errors
from app.models import Assessment, AssessmentQuestionResult, Career, StudentProfile

router = APIRouter(tags=["Readiness"], responses=errors(401, 409, 422, 503))
NextStep = Literal["choose_or_explore_track", "start_assessment"]


def guidance(next_step: NextStep, message: str) -> APIError:
    return APIError(
        409,
        "READINESS_PREREQUISITES_MISSING",
        message,
        {"next_step": next_step, "missing_prerequisites": [next_step]},
    )


def error_example(detail: ErrorDetail):
    return {"value": ErrorResponse(error=detail).model_dump()}


@router.get(
    "/readiness",
    summary="Check readiness for the selected career",
    description=(
        "Requires the student's access token. Omit trackId to use the onboarding career. "
        "The live endpoint checks persisted track and assessment evidence. "
        "A readiness score requires the CV analysis integration and readiness engine."
    ),
    status_code=503,
    responses={
        409: {
            "model": ErrorResponse,
            "content": {"application/json": {"examples": {
                "choose_track": error_example(
                    guidance("choose_or_explore_track", "Choose or explore a career track first.").detail
                ),
                "complete_assessment": error_example(
                    guidance("start_assessment", "Complete an assessment for this track.").detail
                ),
            }}},
        },
        503: {
            "model": ErrorResponse,
            "content": {"application/json": {"examples": {
                "unavailable": error_example(ErrorDetail(
                    code="READINESS_UNAVAILABLE", message="Readiness calculation is temporarily unavailable."
                )),
            }}},
        },
    },
)
def readiness(
    db: DB,
    student: CurrentStudent,
    track_id: Annotated[str | None, Query(alias="trackId", min_length=1, max_length=50)] = None,
):
    if track_id is None:
        profile = db.get(StudentProfile, student.id)
        track_id = profile.career_id if profile else None
    if track_id is None or db.get(Career, track_id) is None:
        raise guidance("choose_or_explore_track", "Choose or explore a career track first.")

    attempt = db.scalar(
        select(Assessment)
        .where(Assessment.student_id == student.id, Assessment.career_id == track_id,
               Assessment.submitted_at.is_not(None))
        .order_by(Assessment.submitted_at.desc(), Assessment.id.desc())
        .limit(1)
    )
    if attempt is None:
        raise guidance("start_assessment", "Complete an assessment for this track.")

    recorded = db.scalars(
        select(AssessmentQuestionResult.question_id).where(AssessmentQuestionResult.assessment_id == attempt.id)
    ).all()
    if not recorded or set(recorded) != set(attempt.question_ids):
        raise guidance("start_assessment", "Start a new assessment to record question-level results.")

    raise APIError(503, "READINESS_UNAVAILABLE", "Readiness calculation is temporarily unavailable.")
