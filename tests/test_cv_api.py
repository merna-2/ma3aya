"""CV upload API (stage 4): upload checks, the background job, /cv/latest and the link to readiness.
Test CVs are built in memory, so no real CV is stored in the repo."""

import io
import shutil
import sys
from pathlib import Path

import docx
import pytest
from sqlalchemy import select

from app.models import CvAnalysis, CvSkill
from test_api import database_url, onboard, request, sign_in, start_client  # noqa: F401 (fixture)

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
CV_LINES = [
    "Test Student", "github.com/test-student", "test.student@example.com",
    "SUMMARY", "Computer science student who builds backend services.",
    "EDUCATION", "B.Sc. Computer Science, Expected 2027",
    "SKILLS", "Python, FastAPI, PostgreSQL, Docker, Git",
    "PROJECTS", "Built a REST API with FastAPI and PostgreSQL serving 500 daily requests",
    "Cut the test suite time by 40% with Docker",
    "Deployed 3 services with Git and Docker",
]


def make_docx(lines=CV_LINES) -> bytes:
    document = docx.Document()
    for line in lines:
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def upload(client, headers, data, filename="cv.docx", content_type=DOCX, status=202):
    return request(client, "POST", "/cv", status, headers=headers, files={"file": (filename, data, content_type)})


def test_upload_time_errors_come_back_at_once(database_url):
    with start_client(database_url, 3) as client:
        request(client, "POST", "/cv", 401, files={"file": ("cv.docx", make_docx(), DOCX)})
        headers, _ = sign_in(client)
        image = upload(client, headers, b"....", "cv.heic", "image/heic", status=415)
        assert image["error"]["code"] == "UNSUPPORTED_FILE_TYPE"
        assert image["error"]["details"]["reason"] == "image_file"
        empty = upload(client, headers, b"", status=422)
        assert empty["error"]["code"] == "FILE_EMPTY"
        large = upload(client, headers, b"x" * (5 * 1024 * 1024 + 10), status=413)
        assert large["error"]["code"] == "FILE_TOO_LARGE"
        assert large["error"]["details"]["max_mb"] == 5.0
        with client.app.state.session_factory() as db:
            assert db.scalars(select(CvAnalysis)).all() == []  # nothing stored for a rejected upload


def test_upload_runs_the_analysis_and_stores_the_result_without_the_text(database_url):
    with start_client(database_url, 3) as client:
        headers, _ = sign_in(client)
        request(client, "GET", "/cv/latest", 404, headers=headers)
        job = upload(client, headers, make_docx())["data"]
        assert job["status"] == "PROCESSING" and job["step"] == "file_received" and job["cv_id"] is None

        done = request(client, "GET", f"/cv/jobs/{job['job_id']}", headers=headers)["data"]
        assert done["status"] == "DONE" and done["step"] is None and done["error"] is None

        latest = request(client, "GET", "/cv/latest", headers=headers)["data"]
        assert latest["cv_id"] == done["cv_id"]
        assert latest["file"] == {"filename": "cv.docx", "file_type": "docx",
                                  "size_bytes": len(make_docx()), "page_count": None}
        assert latest["analyzed_at"].endswith(("Z", "+00:00"))
        codes = {s["skill_code"]: s["level"] for s in latest["skills"]}
        assert {"python", "fastapi", "docker", "git"} <= codes.keys()
        assert codes["fastapi"] == 2  # used in a project (D1)
        assert latest["cv_score"]["max"] == 100
        assert "text" not in latest["extraction"]
        # The CV text is never stored; only lines the score explains (quantified examples) come back.
        assert "who builds backend services" not in str(latest)

        with client.app.state.session_factory() as db:
            row = db.get(CvAnalysis, done["cv_id"])
            assert row.overall_score == latest["cv_score"]["value"]
            skills = {s.skill_id: s.cv_level for s in db.scalars(select(CvSkill)).all()}
            assert skills == codes

        other, _ = sign_in(client, "another@example.com")
        missing = request(client, "GET", f"/cv/jobs/{job['job_id']}", 404, headers=other)
        assert missing["error"]["code"] == "CV_JOB_NOT_FOUND"
        request(client, "GET", "/cv/latest", 404, headers=other)


def test_job_time_errors_end_the_job_as_failed(database_url):
    with start_client(database_url, 3) as client:
        headers, _ = sign_in(client)
        job = upload(client, headers, b"this is not a pdf", "cv.pdf", "application/pdf")["data"]
        failed = request(client, "GET", f"/cv/jobs/{job['job_id']}", headers=headers)["data"]
        assert failed["status"] == "FAILED" and failed["cv_id"] is None
        assert failed["error"]["code"] == "FILE_CORRUPTED"
        assert request(client, "GET", "/cv/latest", 404, headers=headers)["error"]["code"] == "NO_CV"


def test_readiness_reads_the_cv_score_and_cv_skills(database_url):
    with start_client(database_url, 3) as client:
        headers, _ = sign_in(client)
        onboard(client, headers)
        attempt = request(client, "POST", "/assessments", 201, headers=headers)
        answers = {"answers": [{"question_id": q["id"], "option_index": 0} for q in attempt["questions"]]}
        request(client, "POST", f"/assessments/{attempt['id']}/submit", headers=headers, json=answers)
        assert request(client, "GET", "/readiness", 409, headers=headers)["error"]["code"] == "NO_CV_SCORE"

        job = upload(client, headers, make_docx())["data"]
        latest = request(client, "GET", "/cv/latest", headers=headers)["data"]
        readiness = request(client, "GET", "/readiness", headers=headers)["data"]
        assert readiness["components"]["cv_score"] == latest["cv_score"]["value"]
        assert readiness["cv_source"]["cv_id"] == latest["cv_id"]
        assert request(client, "GET", f"/cv/jobs/{job['job_id']}", headers=headers)["data"]["cv_id"] == latest["cv_id"]


needs_tesseract = pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract not installed")


@needs_tesseract
def test_image_cv_upload_is_analyzed_and_stores_no_cv_words(database_url):
    sys.path.insert(0, str(Path(__file__).parent / "cv_analyzer"))
    from cv_images import image_bytes, make_cv_image
    with start_client(database_url, 3) as client:
        headers, _ = sign_in(client)
        data = image_bytes(make_cv_image(), "JPEG", quality=90)
        job = upload(client, headers, data, "cv.jpeg", "image/jpeg")["data"]
        done = request(client, "GET", f"/cv/jobs/{job['job_id']}", headers=headers)["data"]
        assert done["status"] == "DONE"
        latest = request(client, "GET", "/cv/latest", headers=headers)["data"]
        assert latest["file"]["file_type"] == "jpg" and latest["evaluation"] == "complete"
        assert latest["extraction"]["method"] == "ocr"
        assert latest["extraction"]["ocr_quality"]["low_quality"] is False
        assert "ocr_uncertain_words" not in latest["extraction"]      # CV words are never stored
