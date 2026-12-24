"""Seed the five invented demo students (spec §4.3) into a database.

The students come from PROFILES in scripts/readiness/demo_profiles.py, so the demo shows
the same Employability Scores as that script and as the book (table 6.2). This is a
manual demo tool, not a migration: demo data must never reach a real database by itself.

    docker compose exec api python scripts/demo/seed_demo_students.py --yes
    docker compose exec api python scripts/demo/seed_demo_students.py --verify-only

What it writes, for each of the five demo students (demo.p1@example.com ... p5):
  students, student_profiles   the account and its chosen track
  assessments +                one submitted attempt of 10 REAL questions of that track
  assessment_question_results  (question_bank), with the easy/medium/hard answers of the profile
  student_skills               the profile's assessment skills (assessment_level)
  cv_analyses + cv_skills      one DONE analysis with an overall score and the CV skills

Idempotent: running it twice leaves the same five students, never duplicates. On every run
it resets the assessment, the CV analysis and the skills of THESE five students only (a
roadmap_level they gained in the UI is reset too). Other students are never touched.

Passwords: DEMO_PASSWORD (min 8 chars) if set, otherwise a random one printed once. It is
applied only when an account is created; an existing account keeps its password.

After writing, the script reads the scores back through the same functions GET /readiness
uses and compares them with the engine's score for the profile. It exits 1 on any mismatch.
"""

from __future__ import annotations

import argparse
import os
import secrets
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import delete, inspect, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "readiness"))

import demo_profiles as demo  # noqa: E402
from app.auth import passwords  # noqa: E402
from app.database import make_session_factory  # noqa: E402
from app.models import (  # noqa: E402
    Assessment,
    AssessmentQuestionResult,
    Career,
    CvAnalysis,
    CvSkill,
    Question,
    Skill,
    Student,
    StudentProfile,
    StudentSkill,
)
from app.readiness import ENGINE, build_input, latest_valid_attempt  # noqa: E402
from app.readiness_engine import get_readiness  # noqa: E402
from app.readiness_inputs import DIFFICULTY_BY_LEVEL  # noqa: E402
from app.settings import Settings  # noqa: E402

REQUIRED_TABLES = (
    "students", "student_profiles", "skills", "careers", "question_bank", "assessments",
    "assessment_question_results", "student_skills", "cv_analyses", "cv_skills",
)
FINISHED_AT = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)  # fixed, so reruns are identical
NAMESPACE = uuid.UUID("6d0c7f3e-5a1b-4c1e-9b7a-0d3e2f4a8c11")  # for the deterministic CV job ids

# Invented onboarding answers per demo student (values allowed by OnboardingInput).
ACCOUNTS = {
    "p1": ("Demo Backend Graduate", "graduate", "projects", "Junior backend developer", 10),
    "p2": ("Demo Frontend Junior", "third", "projects", "Frontend internship", 8),
    "p3": ("Demo Data Beginner", "second", "coursework", "Learn data analysis", 5),
    "p4": ("Demo Flutter Developer", "fourth", "projects", "Mobile developer role", 10),
    "p5": ("Demo DevOps Student", "fourth", "coursework", "Cloud engineer", 6),
}


class SeedError(Exception):
    pass


def email_of(profile: demo.Profile) -> str:
    return f"demo.{profile.key}@example.com"


def check_schema(session: Session) -> None:
    tables = set(inspect(session.get_bind()).get_table_names())
    missing = [t for t in REQUIRED_TABLES if t not in tables]
    if missing:
        raise SeedError(f"tables missing: {', '.join(missing)}. Run `alembic upgrade head` first.")


def check_codes(session: Session) -> None:
    known = set(session.scalars(select(Skill.id)).all())
    used = {code for p in demo.PROFILES for code in (*p.cv_skills, *p.assessment_skills)}
    if used - known:
        raise SeedError(f"skills not in the skills table: {sorted(used - known)}")
    careers = set(session.scalars(select(Career.id)).all())
    if {p.track for p in demo.PROFILES} - careers:
        raise SeedError(f"tracks not in the careers table: {sorted({p.track for p in demo.PROFILES} - careers)}")


def pick_questions(session: Session, profile: demo.Profile) -> list[tuple[Question, bool]]:
    """Real questions of the profile's track, by difficulty, in catalog order. The first
    `correct` of each difficulty are marked correct (the engine only reads difficulty and
    correctness, never which question it was)."""
    rows = session.scalars(
        select(Question)
        .where(Question.career_id == profile.track, Question.catalog_position.is_not(None))
        .order_by(Question.catalog_position)
    ).all()
    by_difficulty: dict[str, list[Question]] = {}
    for q in rows:
        by_difficulty.setdefault(q.difficulty, []).append(q)
    picked: list[tuple[Question, bool]] = []
    for difficulty, correct, total in profile.answers:
        pool = by_difficulty.get(difficulty, [])
        if len(pool) < total:
            raise SeedError(f"{profile.track}: needs {total} {difficulty} questions, the bank has {len(pool)}")
        for i, q in enumerate(pool[:total]):
            if DIFFICULTY_BY_LEVEL.get(q.level) != difficulty:
                raise SeedError(f"question {q.id}: level {q.level} does not match difficulty {difficulty}")
            picked.append((q, i < correct))
    return picked


def reset_student_data(session: Session, student_id: int) -> None:
    """Delete only what this script recreates, child rows first (SQLite does not cascade)."""
    attempts = select(Assessment.id).where(Assessment.student_id == student_id)
    analyses = select(CvAnalysis.id).where(CvAnalysis.student_id == student_id)
    session.execute(delete(AssessmentQuestionResult).where(AssessmentQuestionResult.assessment_id.in_(attempts)))
    session.execute(delete(Assessment).where(Assessment.student_id == student_id))
    session.execute(delete(CvSkill).where(CvSkill.analysis_id.in_(analyses)))
    session.execute(delete(CvAnalysis).where(CvAnalysis.student_id == student_id))
    session.execute(delete(StudentSkill).where(StudentSkill.student_id == student_id))


def seed_profile(session: Session, profile: demo.Profile, password: str) -> bool:
    """Write one demo student. Returns True when the account was created (False: it existed)."""
    name, year, background, goal, hours = ACCOUNTS[profile.key]
    student = session.scalar(select(Student).where(Student.email == email_of(profile)))
    created = student is None
    if created:
        student = Student(email=email_of(profile), name=name, password_hash=passwords.hash(password))
        session.add(student)
        session.flush()

    values = dict(career_id=profile.track, academic_year=year, background=background, goal=goal,
                  market="both", mentor_tone="friendly", has_cv=True, hours_per_week=hours, language="en")
    row = session.get(StudentProfile, student.id)
    if row is None:
        session.add(StudentProfile(student_id=student.id, **values))
    else:
        for key, value in values.items():
            setattr(row, key, value)

    reset_student_data(session, student.id)
    questions = pick_questions(session, profile)
    attempt = Assessment(
        student_id=student.id, career_id=profile.track, question_ids=[q.id for q, _ in questions],
        skill_levels=dict(profile.assessment_skills), submitted_at=FINISHED_AT,
    )
    session.add(attempt)
    session.flush()
    for q, is_correct in questions:
        session.add(AssessmentQuestionResult(
            assessment_id=attempt.id, question_id=q.id, question_level=q.level, is_correct=is_correct))
    for skill, level in profile.assessment_skills.items():
        session.add(StudentSkill(student_id=student.id, skill_id=skill, level=level, assessment_level=level))

    analysis = CvAnalysis(
        job_id=str(uuid.uuid5(NAMESPACE, profile.key)), student_id=student.id,
        filename=f"demo_{profile.key}.pdf", file_type="pdf", size_bytes=1, status="DONE",
        evaluation="complete", overall_score=profile.cv_score, result={"demo": True},
        analyzer_version="demo-seed", created_at=FINISHED_AT, finished_at=FINISHED_AT,
    )
    session.add(analysis)
    session.flush()
    for skill, level in profile.cv_skills.items():
        session.add(CvSkill(
            analysis_id=analysis.id, skill_id=skill, cv_level=level,
            found_in=["projects" if level >= 2 else "skills"], matched_terms=[skill.replace("_", " ")]))
    return created


def db_outcome(session: Session, profile: demo.Profile):
    """What GET /readiness computes for this student, minus HTTP and auth."""
    student = session.scalar(select(Student).where(Student.email == email_of(profile)))
    if student is None:
        raise SeedError(f"{email_of(profile)} is not in the database")
    row = session.get(StudentProfile, student.id)
    career = session.get(Career, row.career_id)
    attempt, _ = latest_valid_attempt(session, student.id, career.id)
    return get_readiness(ENGINE, build_input(session, student.id, career.id, career, attempt), lambda: None)


def verify(session: Session) -> bool:
    ok = True
    print(f"{'profile':8} {'track':13} {'expected':>8} {'database':>8}  result")
    for p in demo.PROFILES:
        expected = get_readiness(ENGINE, demo.build(p), lambda: None).body["data"]
        outcome = db_outcome(session, p)
        if outcome.http_status != 200:
            print(f"{p.key:8} {p.track:13} {expected['employability_score']['value']:>8} {'-':>8}  "
                  f"FAIL: HTTP {outcome.http_status} {outcome.body['error']['code']}")
            ok = False
            continue
        got = outcome.body["data"]
        same = (got["employability_score"]["value"] == expected["employability_score"]["value"]
                and got["components"] == expected["components"])
        ok = ok and same
        print(f"{p.key:8} {p.track:13} {expected['employability_score']['value']:>8} "
              f"{got['employability_score']['value']:>8}  {'ok' if same else 'FAIL: components differ'}")
    return ok


def seed_all(session_factory, password: str) -> list[str]:
    """Write the five students in one transaction. Returns the emails created in this run."""
    created: list[str] = []
    with session_factory() as session:
        try:
            check_schema(session)
            check_codes(session)
            for p in demo.PROFILES:
                if seed_profile(session, p, password):
                    created.append(email_of(p))
            session.commit()
        except Exception:
            session.rollback()
            raise
    return created


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed the five demo students (manual demo tool).")
    parser.add_argument("--yes", action="store_true", help="confirm writing to the database shown below")
    parser.add_argument("--verify-only", action="store_true", help="only compare the stored data with the engine")
    parser.add_argument("--database-url", default=None, help="default: DATABASE_URL or the POSTGRES_* settings")
    args = parser.parse_args(argv)

    url = args.database_url or Settings.from_env().database_url
    target = make_url(url) if isinstance(url, str) else url
    print(f"Database: {target.drivername}://{target.host or ''}/{target.database or ''}")
    if not args.yes and not args.verify_only:
        print("Nothing written. Re-run with --yes to seed the five demo students into this database.")
        return 2

    session_factory = make_session_factory(url)
    try:
        if not args.verify_only:
            password = os.getenv("DEMO_PASSWORD") or secrets.token_urlsafe(12)
            if len(password) < 8:
                raise SeedError("DEMO_PASSWORD must have at least 8 characters")
            created = seed_all(session_factory, password)
            print(f"Seeded {len(demo.PROFILES)} demo students ({len(created)} accounts created, "
                  f"{len(demo.PROFILES) - len(created)} existed).")
            if created and not os.getenv("DEMO_PASSWORD"):
                print(f"Password of the new accounts (shown once): {password}")
        with session_factory() as session:
            return 0 if verify(session) else 1
    except SeedError as exc:
        print(f"Seed failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
