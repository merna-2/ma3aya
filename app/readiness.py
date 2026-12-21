import logging
from types import SimpleNamespace
from typing import Annotated, Any

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import CurrentStudent
from app.cv import as_utc
from app.database import DB
from app.errors import APIError, ErrorDetail, ErrorResponse, errors
from app.models import (
    Assessment,
    AssessmentQuestionResult,
    Career,
    CareerRequiredSkill,
    CareerSkillDemand,
    CvAnalysis,
    CvSkill,
    Question,
    Skill,
    StudentProfile,
    StudentSkill,
)
from app.readiness_engine import (
    CvSource,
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

log = logging.getLogger(__name__)
router = APIRouter(tags=["Readiness"], responses=errors(401, 404, 409, 422, 500, 503))
ENGINE = EmployabilityEngine()
LEGACY_ASSESSMENT_MESSAGE = "Start a new assessment with the current question bank."


def error_example(detail: ErrorDetail):
    return {"value": ErrorResponse(error=detail).model_dump()}


def done_cv_analyses(db: Session, student_id: int) -> list[SimpleNamespace]:
    """DONE analyses as plain rows with a timezone-aware finished_at (SQLite returns naive)."""
    rows = db.execute(
        select(CvAnalysis.id, CvAnalysis.overall_score, CvAnalysis.finished_at)
        .where(CvAnalysis.student_id == student_id, CvAnalysis.status == "DONE")
    ).all()
    return [SimpleNamespace(id=r.id, overall_score=r.overall_score, finished_at=as_utc(r.finished_at)) for r in rows]


def latest_cv_score(db: Session, student_id: int) -> int | None:
    """Overall score of the student's latest CV analysis that has one (N1: a
    DONE-with-partial-evaluation analysis has no overall score and is skipped)."""
    return cv_score_from_analyses(done_cv_analyses(db, student_id))


def latest_cv_source(db: Session, student_id: int) -> CvSource | None:
    """Which analysis latest_cv_score() came from (D-C15)."""
    return cv_source_from_analyses(done_cv_analyses(db, student_id))


def latest_cv_skills(db: Session, student_id: int) -> list[CvSkill]:
    """Skills of the same analysis latest_cv_score() and latest_cv_source() use (D-C12, C23):
    score, cv_source and cv_level all describe one CV. A newer DONE analysis without an
    overall score (partial, N1) is skipped here too, so the evidence never mixes two CVs."""
    return cv_skills_of(db, latest_cv_source(db, student_id))


def cv_skills_of(db: Session, source: CvSource | None) -> list[CvSkill]:
    if source is None:
        return []
    return list(db.scalars(select(CvSkill).where(CvSkill.analysis_id == source.cv_id)).all())


def build_input(
    db: Session,
    student_id: int,
    track_id: str | None,
    career: Career | None,
    attempt: Assessment | None,
) -> ReadinessInput:
    """Fetch everything the engine needs. The engine, not this function, decides
    which prerequisite is missing (spec §1.2, D-C10; U-1..U-4 agreed with the backend)."""
    track = None
    demand = None
    if career is not None:
        requirements = db.scalars(select(CareerRequiredSkill).where(CareerRequiredSkill.career_id == career.id)).all()
        track = Track(career.id, career.name, career.is_active, requirements_from_rows(requirements))
        demand = demand_from_rows(
            db.scalars(select(CareerSkillDemand).where(CareerSkillDemand.career_id == career.id)).all()
        )
    assessment = None
    if attempt is not None and career is not None:
        results = db.scalars(
            select(AssessmentQuestionResult)
            .join(Question, Question.id == AssessmentQuestionResult.question_id)
            .where(AssessmentQuestionResult.assessment_id == attempt.id, Question.career_id == career.id)
        ).all()
        assessment = assessment_from_results(career.id, results)
    skills = db.scalars(select(StudentSkill).where(StudentSkill.student_id == student_id)).all()
    names = dict(db.execute(select(Skill.id, Skill.name)).tuples().all())
    # latest_cv_score / latest_cv_source / latest_cv_skills all pick the same analysis (C23); they stay
    # separate calls so tests can stub latest_cv_score() on its own.
    return ReadinessInput(
        track_id=track_id,
        track=track,
        cv_score=latest_cv_score(db, student_id),
        cv_source=latest_cv_source(db, student_id),
        assessment=assessment,
        student_skills=student_skills_from_rows(skills) + cv_skills_from_rows(latest_cv_skills(db, student_id)),
        skill_names=names,
        skill_demand=demand,
    )


def latest_valid_attempt(db: Session, student_id: int, track_id: str) -> tuple[Assessment | None, bool]:
    """Latest submitted attempt for the track, and whether one was rejected as legacy
    (submitted before per-question evidence was stored, or for an older question bank)."""
    attempt = db.scalar(
        select(Assessment)
        .where(Assessment.student_id == student_id, Assessment.career_id == track_id,
               Assessment.submitted_at.is_not(None))
        .order_by(Assessment.submitted_at.desc(), Assessment.id.desc())
        .limit(1)
    )
    if attempt is None:
        return None, False
    recorded = db.scalars(
        select(AssessmentQuestionResult.question_id)
        .join(Question, Question.id == AssessmentQuestionResult.question_id)
        .where(AssessmentQuestionResult.assessment_id == attempt.id, Question.career_id == track_id)
    ).all()
    if not recorded or set(recorded) != set(attempt.question_ids):
        return None, True
    return attempt, False


def example(code: str, message: str, details: dict[str, Any]) -> dict[str, Any]:
    return error_example(ErrorDetail(code=code, message=message, details=details))


@router.get(
    "/readiness",
    summary="Check readiness for the selected career",
    description=(
        "Requires the student's access token. Omit trackId to use the onboarding career. "
        "Returns the Employability Score (rule-based, formula readiness-0.3) when the track, "
        "a completed assessment for that track and a CV score exist; otherwise 409 with next_step."
    ),
    responses={
        404: {
            "model": ErrorResponse,
            "content": {"application/json": {"examples": {
                "unknown_track": example("TRACK_NOT_FOUND", "This track doesn't exist.", {"track_id": "game-dev"}),
            }}},
        },
        409: {
            "model": ErrorResponse,
            "content": {"application/json": {"examples": {
                "choose_track": example(
                    "TRACK_SELECTION_REQUIRED",
                    "Pick a track first — or keep exploring. Your Employability Score is calculated for a specific track.",
                    {"missing_prerequisites": ["track"], "next_step": "choose_or_explore_track"},
                ),
                "track_not_supported": example(
                    "TRACK_NOT_SUPPORTED",
                    "Employability Scores aren't available for this track yet. You can still use your roadmap and mentor.",
                    {"track_id": "backend", "next_step": "choose_or_explore_track"},
                ),
                "complete_assessment": example(
                    "NO_ASSESSMENT",
                    "Complete the diagnostic assessment for this track to see your Employability Score.",
                    {"track_id": "backend", "missing_prerequisites": ["assessment", "cv"], "next_step": "start_assessment"},
                ),
                "upload_cv": example(
                    "NO_CV_SCORE",
                    "Upload your CV so we can analyze it — your Employability Score appears after that.",
                    {"track_id": "backend", "missing_prerequisites": ["cv"], "next_step": "upload_cv"},
                ),
            }}},
        },
        503: {
            "model": ErrorResponse,
            "content": {"application/json": {"examples": {
                "unavailable": example(
                    "READINESS_UNAVAILABLE",
                    "We couldn't calculate your score right now. Please try again in a few minutes.",
                    {},
                ),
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
    career = db.get(Career, track_id) if track_id is not None else None
    attempt, legacy = latest_valid_attempt(db, student.id, track_id) if career is not None else (None, False)

    try:
        engine_input = build_input(db, student.id, track_id, career, attempt)
    except InvalidDataError:
        log.exception("readiness input violates the data contract")
        raise APIError(500, "INTERNAL_ERROR", "Something went wrong on our side.", {}) from None

    # No stored readiness results yet, so there is no stale score to fall back on (spec §5.3).
    outcome = get_readiness(ENGINE, engine_input, load_previous=lambda: None)
    if outcome.http_status == 200:
        return JSONResponse(outcome.body)
    error = outcome.body["error"]
    message = LEGACY_ASSESSMENT_MESSAGE if legacy and error["code"] == "NO_ASSESSMENT" else error["message"]
    # details exactly as the engine builds them: prerequisite names, track_id when known, {} when empty (U-2..U-4)
    raise APIError(outcome.http_status, error["code"], message, error["details"])
