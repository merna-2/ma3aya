"""The demo seed (scripts/demo/seed_demo_students.py) reproduces the demo and book scores.

After seeding, GET /readiness for each demo student must return the score that
scripts/readiness/demo_profiles.py prints (88, 67, 26, 68, 44), and seeding twice must not
duplicate anything.
"""

import sys
from pathlib import Path

import pytest
from sqlalchemy import func, select

from test_api import database_url, request, start_client  # noqa: F401 (database_url is a fixture)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "demo"))

import seed_demo_students as seed  # noqa: E402
from app.database import make_session_factory  # noqa: E402
from app.models import Assessment, CvAnalysis, CvSkill, Student, StudentSkill  # noqa: E402

PASSWORD = "demo-pass-123"
EXPECTED = {"p1": 88, "p2": 67, "p3": 26, "p4": 68, "p5": 44}


def counts(session_factory):
    with session_factory() as db:
        return {
            "students": db.scalar(select(func.count()).select_from(Student)),
            "assessments": db.scalar(select(func.count()).select_from(Assessment)),
            "cv_analyses": db.scalar(select(func.count()).select_from(CvAnalysis)),
            "cv_skills": db.scalar(select(func.count()).select_from(CvSkill)),
            "student_skills": db.scalar(select(func.count()).select_from(StudentSkill)),
        }


def test_seeded_students_get_the_demo_scores_through_the_api_and_reseeding_adds_nothing(database_url):
    with start_client(database_url, 3) as client:
        session_factory = make_session_factory(database_url)
        created = seed.seed_all(session_factory, PASSWORD)
        assert len(created) == 5
        first = counts(session_factory)
        assert first["students"] == 5 and first["assessments"] == 5 and first["cv_analyses"] == 5

        for profile in seed.demo.PROFILES:
            tokens = request(client, "POST", "/auth/login", json={"email": seed.email_of(profile), "password": PASSWORD})
            headers = {"Authorization": f"Bearer {tokens['access_token']}"}
            data = request(client, "GET", "/readiness", 200, headers=headers)["data"]
            assert data["employability_score"]["value"] == EXPECTED[profile.key], profile.key

        assert seed.seed_all(session_factory, PASSWORD) == []  # accounts already existed
        assert counts(session_factory) == first

        with session_factory() as db:
            assert seed.verify(db) is True


def test_seed_leaves_other_students_alone(database_url):
    with start_client(database_url, 3) as client:
        session_factory = make_session_factory(database_url)
        request(client, "POST", "/auth/register", 201,
                json={"email": "real@example.com", "password": PASSWORD, "name": "Real Student"})
        seed.seed_all(session_factory, PASSWORD)
        with session_factory() as db:
            real = db.scalar(select(Student).where(Student.email == "real@example.com"))
            assert real is not None
            assert db.scalar(select(func.count()).select_from(Assessment).where(Assessment.student_id == real.id)) == 0


def test_seed_refuses_a_database_without_the_tables(tmp_path):
    empty = make_session_factory(f"sqlite:///{tmp_path / 'empty.db'}")
    with pytest.raises(seed.SeedError, match="alembic upgrade"):
        seed.seed_all(empty, PASSWORD)
