from datetime import datetime, timezone

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.auth import CurrentStudent, lock_student
from app.database import DB
from app.errors import APIError, errors
from app.journey import require_profile
from app.models import Assessment, AssessmentQuestionResult, Career, CareerRequiredSkill, Question, Skill, StudentSkill, utcnow

router = APIRouter(prefix="/assessments", tags=["Assessment"], responses=errors(401, 422))
FOUNDATIONS = {"programming": 1, "git": 1, "problem-solving": 1}


class QuestionOut(BaseModel):
    id: str
    skill_id: str
    prompt: str
    options: list[str]


class AssessmentOut(BaseModel):
    id: int
    career_id: str | None
    questions: list[QuestionOut]
    submitted_at: datetime | None


class Answer(BaseModel):
    question_id: str = Field(max_length=70)
    option_index: int = Field(ge=0)


class Submission(BaseModel):
    answers: list[Answer] = Field(min_length=1, max_length=200)


class AssessmentResult(BaseModel):
    id: int
    career_id: str | None
    submitted_at: datetime
    skill_levels: dict[str, int]


def assessment_questions(db: DB, attempt: Assessment, updated_catalog: bool):
    query = select(Question).where(Question.id.in_(attempt.question_ids))
    if updated_catalog:
        query = query.order_by(Question.catalog_position.nulls_last())
    return list(db.scalars(query.order_by(Question.skill_id, Question.level, Question.id)))


def submission_time(attempt: Assessment):
    if attempt.submitted_at is not None:
        # SQLite returns naive timestamps in local tests. Stored timestamps are UTC.
        return attempt.submitted_at.replace(tzinfo=timezone.utc) if attempt.submitted_at.tzinfo is None else (
            attempt.submitted_at.astimezone(timezone.utc)
        )
    return None


def describe_attempt(db: DB, attempt: Assessment, updated_catalog: bool):
    return AssessmentOut(
        id=attempt.id, career_id=attempt.career_id, submitted_at=submission_time(attempt),
        questions=[QuestionOut(id=q.id, skill_id=q.skill_id, prompt=q.prompt, options=q.options)
                   for q in assessment_questions(db, attempt, updated_catalog)],
    )


def find_attempt(db: DB, student_id: int, assessment_id: int):
    attempt = db.get(Assessment, assessment_id)
    if attempt is None or attempt.student_id != student_id:
        raise APIError(404, "assessment_not_found", "Assessment not found.")
    return attempt


def question_ids_for_career(db: DB, career_id: str | None, updated_catalog: bool):
    if updated_catalog:
        if career_id is None:
            return list(db.scalars(
                select(Question.id).join(Skill, Skill.id == Question.skill_id)
                .join(Career, Career.id == Question.career_id)
                .where(Skill.is_current, Skill.is_core, Question.difficulty == "easy", Career.is_active)
                .order_by(Question.catalog_position)
            ))
        if db.get(Career, career_id).is_active:
            return list(db.scalars(select(Question.id).where(
                Question.career_id == career_id
            ).order_by(Question.catalog_position)))
    skill_ids = set(FOUNDATIONS)
    if career_id is not None:
        skill_ids.update(db.scalars(select(CareerRequiredSkill.skill_id).where(
            CareerRequiredSkill.career_id == career_id
        )))
    query = select(Question.id).where(Question.skill_id.in_(skill_ids))
    if updated_catalog:
        query = query.where(Question.career_id.is_(None))
    return list(db.scalars(query.order_by(Question.id)))


@router.post("", status_code=201, responses=errors(409))
def start_assessment(request: Request, db: DB, student: CurrentStudent) -> AssessmentOut:
    lock_student(db, student)
    profile = require_profile(db, student.id)
    updated_catalog = request.app.state.settings.release >= 3
    questions = question_ids_for_career(db, profile.career_id, updated_catalog)
    if not questions:
        raise APIError(409, "assessment_unavailable", "Questions are unavailable for this track.")
    attempt = Assessment(student_id=student.id, career_id=profile.career_id, question_ids=questions)
    db.add(attempt)
    db.commit()
    return describe_attempt(db, attempt, updated_catalog)


@router.get("/{assessment_id}", responses=errors(404))
def read_assessment(assessment_id: int, request: Request, db: DB, student: CurrentStudent) -> AssessmentOut:
    return describe_attempt(db, find_attempt(db, student.id, assessment_id), request.app.state.settings.release >= 3)


@router.post("/{assessment_id}/submit", responses=errors(404, 409))
def submit_assessment(
    assessment_id: int, data: Submission, request: Request, db: DB, student: CurrentStudent,
) -> AssessmentResult:
    lock_student(db, student)
    attempt = find_attempt(db, student.id, assessment_id)
    if attempt.submitted_at is not None:
        raise APIError(409, "assessment_submitted", "This assessment is already submitted.")
    answers = {answer.question_id: answer.option_index for answer in data.answers}
    if len(answers) != len(data.answers) or answers.keys() != set(attempt.question_ids):
        raise APIError(422, "invalid_answers", "Submit one answer for every question in the assessment.")

    skill_levels = {}
    updated_catalog = request.app.state.settings.release >= 3
    questions = assessment_questions(db, attempt, updated_catalog)
    if len(questions) != len(attempt.question_ids):
        raise APIError(409, "assessment_questions_changed", "Some questions are no longer available. Start a new assessment.")
    for question in questions:
        option = answers[question.id]
        if option >= len(question.options):
            raise APIError(422, "invalid_option", "An answer uses an invalid option index.",
                           {"question_id": question.id})
        current = skill_levels.setdefault(question.skill_id, 0)
        is_correct = option == question.correct_index
        if is_correct:
            skill_levels[question.skill_id] = max(current, question.level)
        if updated_catalog:
            db.add(AssessmentQuestionResult(
                assessment_id=attempt.id, question_id=question.id,
                question_level=question.level, is_correct=is_correct,
            ))

    for skill_id, level in skill_levels.items():
        saved = db.get(StudentSkill, (student.id, skill_id))
        if saved is None:
            db.add(StudentSkill(student_id=student.id, skill_id=skill_id, assessment_level=level, level=level))
        else:
            saved.assessment_level = level
            saved.level = max(level, saved.roadmap_level)
    attempt.skill_levels = skill_levels
    attempt.submitted_at = utcnow()
    db.commit()
    return assessment_result(attempt)


def assessment_result(attempt: Assessment):
    return AssessmentResult(id=attempt.id, career_id=attempt.career_id,
                            submitted_at=submission_time(attempt), skill_levels=attempt.skill_levels)


@router.get("/{assessment_id}/result", responses=errors(404, 409))
def read_result(assessment_id: int, db: DB, student: CurrentStudent) -> AssessmentResult:
    attempt = find_attempt(db, student.id, assessment_id)
    if attempt.submitted_at is None:
        raise APIError(409, "assessment_pending", "Submit the assessment first.")
    return assessment_result(attempt)
