"""CV upload and analysis (Nayera, stage 4). The analysis itself is the cv_analyzer package.

POST /cv checks the file (type, empty, size: errors.UPLOAD_TIME_ERRORS) and answers 202 with
a job_id; a background task runs the analysis and stores each step, so GET /cv/jobs/{job_id}
can show the four steps of design B-06. Errors found inside the job (corrupted, password,
no readable text, not English) end the job as FAILED. PNG/JPG CVs and scanned PDFs are read
with OCR (SUP-5, D22). Nothing about the file is stored but the result, without the CV text
(the OCR's uncertain words are CV text too, so they are dropped). Success bodies use {success, data}, as readiness does.

Background jobs (S10 / D17, Mayada 2026-12-18): FastAPI BackgroundTasks in the API process,
for this stage only, until the team agrees on the final job system. A job that was running
when the process stopped stays PROCESSING.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.auth import CurrentStudent
from app.database import DB
from app.errors import APIError, errors
from app.models import CvAnalysis, CvSkill, Skill, utcnow
from cv_analyzer import CVProcessingError, check_upload
from cv_analyzer.analyzer import STATUS_DONE, analyze_file
from cv_analyzer.config import DEFAULT_CONFIG

log = logging.getLogger(__name__)
router = APIRouter(prefix="/cv", tags=["CV"], responses=errors(401, 422))

PROCESSING = "PROCESSING"
FAILED = "FAILED"
INTERNAL_ERROR = {"code": "INTERNAL_ERROR", "message": "Something went wrong on our side.", "details": {}}


class JobOut(BaseModel):
    job_id: str
    status: Literal["PROCESSING", "DONE", "FAILED"]
    step: str | None = None
    cv_id: int | None = None
    error: dict[str, Any] | None = None


class JobResponse(BaseModel):
    success: bool = True
    data: JobOut


def job_out(row: CvAnalysis) -> JobResponse:
    return JobResponse(data=JobOut(
        job_id=row.job_id, status=row.status, step=row.step if row.status == PROCESSING else None,
        cv_id=row.id if row.status == STATUS_DONE else None, error=row.error,
    ))


@router.post("", status_code=202, response_model=JobResponse, responses=errors(413, 415))
def upload_cv(file: UploadFile, request: Request, background: BackgroundTasks, db: DB, student: CurrentStudent):
    """Upload a CV (multipart field `file`: PDF, DOCX, PNG or JPG, at most 5 MB). Answers 202 with the job to poll."""
    # Read one byte past the limit: enough to reject a large file without loading all of it.
    data = file.file.read(DEFAULT_CONFIG.max_file_bytes + 1)
    filename = file.filename or ""
    try:
        check_upload(data, filename)
    except CVProcessingError as exc:
        details = dict(exc.details)
        if "size_bytes" in details and file.size:
            details["size_bytes"] = file.size
        raise APIError(exc.http_status, exc.code, exc.message, details) from None

    row = CvAnalysis(
        job_id=str(uuid4()), student_id=student.id, filename=filename[-255:],
        file_type=file_type_of(filename), size_bytes=len(data),
        status=PROCESSING, step="file_received",
    )
    db.add(row)
    db.commit()
    background.add_task(run_analysis, request.app.state.session_factory, row.id, data, filename)
    return job_out(row)


@router.get("/jobs/{job_id}", response_model=JobResponse, responses=errors(404))
def get_job(job_id: str, db: DB, student: CurrentStudent):
    row = db.scalar(select(CvAnalysis).where(CvAnalysis.job_id == job_id, CvAnalysis.student_id == student.id))
    if row is None:
        raise APIError(404, "CV_JOB_NOT_FOUND", "This CV analysis doesn't exist.")
    return job_out(row)


@router.get("/latest", responses=errors(404))
def get_latest(db: DB, student: CurrentStudent) -> dict[str, Any]:
    """The student's latest successful (DONE) analysis, complete or partial."""
    row = latest_done(db, student.id)
    if row is None:
        raise APIError(404, "NO_CV", "You haven't uploaded a CV yet.")
    return {"success": True, "data": {
        "cv_id": row.id,
        "status": row.status,
        "evaluation": row.evaluation,
        "analyzed_at": as_utc(row.finished_at),
        "file": {"filename": row.filename, "file_type": row.file_type, "size_bytes": row.size_bytes,
                 "page_count": (row.result.get("extraction") or {}).get("page_count")},
        **row.result,
    }}


def latest_done(db: Session, student_id: int) -> CvAnalysis | None:
    return db.scalar(
        select(CvAnalysis)
        .where(CvAnalysis.student_id == student_id, CvAnalysis.status == STATUS_DONE)
        .order_by(CvAnalysis.finished_at.desc(), CvAnalysis.id.desc())
        .limit(1)
    )


def file_type_of(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return "jpg" if ext == "jpeg" else ext


def as_utc(value: datetime | None) -> datetime | None:
    """SQLite gives naive datetimes back; they were stored in UTC."""
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=timezone.utc)


def stored_result(analysis: dict[str, Any]) -> dict[str, Any]:
    """The analysis as the API returns it, without the CV text and without fields
    that have their own columns (status, evaluation)."""
    extraction = dict(analysis.get("extraction") or {})
    for key in ("text", "links", "char_count", "ocr_uncertain_words"):
        extraction.pop(key, None)
    return {
        "analyzer_version": analysis["analyzer_version"],
        "extraction": extraction,
        "links": analysis["links"],
        "sections_found": analysis["sections_found"],
        "skills": analysis["skills"],
        "unmatched_terms": analysis["unmatched_terms"],
        "cv_score": analysis["cv_score"],
        "cv_score_error": analysis["cv_score_error"],
    }


def run_analysis(session_factory: sessionmaker, analysis_id: int, data: bytes, filename: str) -> None:
    """Background job. Each step is committed so polling sees it; the result, the skills
    and the final status are written in one transaction."""
    with session_factory() as db:
        def on_step(step: str) -> None:
            db.get(CvAnalysis, analysis_id).step = step
            db.commit()

        try:
            analysis = analyze_file(data, filename, on_step=on_step).to_dict()
        except CVProcessingError as exc:
            finish(db, analysis_id, FAILED, error={"code": exc.code, "message": exc.message, "details": exc.details})
            return
        except Exception:
            log.exception("CV analysis %s failed", analysis_id)
            db.rollback()
            finish(db, analysis_id, FAILED, error=INTERNAL_ERROR)
            return

        known = set(db.scalars(select(Skill.id)).all())
        for skill in analysis["skills"]:
            if skill["skill_code"] not in known:  # package taxonomy ahead of the database
                log.warning("CV skill %s is not in the skills table; skipped", skill["skill_code"])
                continue
            db.add(CvSkill(analysis_id=analysis_id, skill_id=skill["skill_code"], cv_level=skill["level"],
                           found_in=skill["found_in"], matched_terms=skill["matched_terms"]))
        score = analysis["cv_score"] or {}
        finish(db, analysis_id, analysis["status"], result=stored_result(analysis),
               evaluation=analysis["evaluation"], overall_score=score.get("value"),
               analyzer_version=analysis["analyzer_version"], error=analysis["cv_score_error"]
               if analysis["status"] != STATUS_DONE else None)


def finish(db: Session, analysis_id: int, status: str, **values: Any) -> None:
    row = db.get(CvAnalysis, analysis_id)
    row.status = status
    row.step = None
    row.finished_at = utcnow()
    for key, value in values.items():
        setattr(row, key, value)
    db.commit()
