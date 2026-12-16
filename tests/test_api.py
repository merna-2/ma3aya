import csv
import json
import os
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from app import roadmap
from app.main import create_app
from app.models import AssessmentQuestionResult, CareerSkillDemand, Question, Skill, StudentSkill
from app.settings import REVISIONS, Settings

ROOT = Path(__file__).resolve().parents[1]
BASE = "/api/v1"
LOGIN = {"email": "student@example.com", "password": "test-pass-123"}


@pytest.fixture
def database_url(tmp_path, monkeypatch):
    postgres_url = os.getenv("MA3AYA_TEST_POSTGRES_URL")
    if postgres_url is None and os.getenv("MA3AYA_TEST_POSTGRES") == "1":
        postgres_url = Settings.from_env().database_url
    if postgres_url is None:
        url = f"sqlite:///{tmp_path / 'test.db'}"
        monkeypatch.setenv("DATABASE_URL", url)
        yield url
        return

    # A unique PostgreSQL schema keeps test writes isolated from the application data.
    schema = f"test_{uuid4().hex}"
    admin = create_engine(postgres_url)
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    url = make_url(postgres_url).update_query_dict({"options": f"-csearch_path={schema}"})
    url = url.render_as_string(hide_password=False)
    monkeypatch.setenv("DATABASE_URL", url)
    try:
        yield url
    finally:
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def start_client(database_url, release):
    config = Config(str(ROOT / "alembic.ini"))
    command.upgrade(config, REVISIONS[release])
    app = create_app(Settings(release, database_url, "test-jwt-secret-at-least-32-characters", []))
    return TestClient(app)


def request(client, method, path, status=200, **kwargs):
    response = client.request(method, BASE + path, **kwargs)
    assert response.status_code == status, response.text
    return response.json() if response.content else None


def sign_in(client, email=LOGIN["email"]):
    login = {**LOGIN, "email": email}
    request(client, "POST", "/auth/register", 201, json={**login, "name": "Student"})
    tokens = request(client, "POST", "/auth/login", json=login)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    return headers, tokens


def onboard(client, headers, career_id="backend"):
    return request(client, "PUT", "/onboarding", headers=headers, json={
        "career_id": career_id, "academic_year": "first", "background": "beginner",
        "goal": "Build a web API", "market": "both", "mentor_tone": "friendly",
        "has_cv": False, "hours_per_week": 5,
    })


def test_release_upgrade_keeps_users_and_hides_unreleased_endpoints(database_url):
    with start_client(database_url, 1) as client:
        headers, _tokens = sign_in(client)
        paths = client.get("/openapi.json").json()["paths"]
        assert BASE + "/onboarding" not in paths
        assert client.get("/health").json()["release"] == 1
        assert client.get("/docs").status_code == 200
    with start_client(database_url, 2) as client:
        assert request(client, "GET", "/auth/me", headers=headers)["email"] == LOGIN["email"]
        assert request(client, "GET", "/onboarding", 409, headers=headers)["error"]["code"] == "onboarding_required"
        onboard(client, headers)
        assert BASE + "/roadmaps" not in client.get("/openapi.json").json()["paths"]
    with start_client(database_url, 3) as client:
        assert request(client, "GET", "/onboarding", headers=headers)["career_id"] == "backend"
        assert client.get("/health").json()["release"] == 3
        engine = create_engine(database_url)
        assert "roadmap_snapshots" in inspect(engine).get_table_names()
        engine.dispose()


def test_auth_rotation_logout_and_duplicate_email(database_url):
    with start_client(database_url, 1) as client:
        headers, tokens = sign_in(client)
        request(client, "POST", "/auth/register", 409, json={**LOGIN, "name": "Duplicate"})
        request(client, "POST", "/auth/login", 401, json={**LOGIN, "password": "incorrect"})
        request(client, "GET", "/auth/me", 401,
                headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
        new_tokens = request(client, "POST", "/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
        request(client, "POST", "/auth/refresh", 401, json={"refresh_token": tokens["refresh_token"]})
        request(client, "POST", "/auth/logout", 204, headers=headers)
        request(client, "GET", "/auth/me", 401,
                headers={"Authorization": f"Bearer {new_tokens['access_token']}"})
        request(client, "POST", "/auth/refresh", 401, json={"refresh_token": new_tokens["refresh_token"]})


def test_assessment_feeds_gap_and_keeps_answers_private(database_url):
    with start_client(database_url, 2) as client:
        headers, _ = sign_in(client)
        assert len(request(client, "GET", "/careers", headers=headers)["items"]) == 12
        assert request(client, "GET", "/skills/resolve?name=React.js", headers=headers)["id"] == "react"
        onboard(client, headers)
        attempt = request(client, "POST", "/assessments", 201, headers=headers)
        path = f"/assessments/{attempt['id']}"
        assert all("correct_index" not in q for q in attempt["questions"])
        request(client, "GET", path + "/result", 409, headers=headers)
        other, _ = sign_in(client, "other@example.com")
        request(client, "GET", path, 404, headers=other)
        request(client, "POST", path + "/submit", 422, headers=headers, json={
            "answers": [{"question_id": attempt["questions"][0]["id"], "option_index": 0}],
        })
        bank = json.loads((ROOT / "migrations/data/0002_catalog.json").read_text(encoding="utf-8"))
        correct = {row["id"]: row["correct_index"] for row in bank["question_bank"]}
        answers = {"answers": [{"question_id": q["id"], "option_index": correct[q["id"]]}
                               for q in attempt["questions"]]}
        result = request(client, "POST", path + "/submit", headers=headers, json=answers)
        assert result["skill_levels"]["sql"] == 2
        assert request(client, "GET", path + "/result", headers=headers) == result
        request(client, "POST", path + "/submit", 409, headers=headers, json=answers)
        gap = request(client, "GET", "/skill-gap", headers=headers)
        sql = next(item for item in gap["items"] if item["skill_id"] == "sql")
        assert sql["status"] == "met" and sql["priority"] == 0
        deployment = next(item for item in gap["items"] if item["skill_id"] == "deployment")
        assert deployment["priority"] == 0  # Level-1 diagnostic validates the baseline requirement.


def test_roadmap_works_without_a_cv_and_replanning_requires_confirmation(database_url, monkeypatch):
    day = date(2026, 12, 12)
    monkeypatch.setattr(roadmap, "today", lambda: day)
    with start_client(database_url, 3) as client:
        headers, _ = sign_in(client)
        onboard(client, headers)
        plan = request(client, "POST", "/roadmaps", headers=headers)
        assert request(client, "POST", "/roadmaps", headers=headers) == plan
        steps = {step["skill_id"]: step for step in plan["steps"]}
        assert steps["python"]["position"] < steps["fastapi"]["position"]
        assert "python" in steps["fastapi"]["blocked_by"]
        current = "/roadmaps/current"
        request(client, "PATCH", f"{current}/steps/{steps['fastapi']['id']}", 409,
                headers=headers, json={"status": "completed"})
        first = plan["focus_step"]
        result = request(client, "PATCH", f"{current}/steps/{first['id']}",
                         headers=headers, json={"status": "completed"})
        assert result["completed_steps"] == 1
        skills = request(client, "GET", "/skill-gap", headers=headers)["items"]
        assert next(skill for skill in skills if skill["skill_id"] == first["skill_id"])["current_level"] > 0
        day += timedelta(days=50)
        delayed = request(client, "GET", current, headers=headers)
        assert delayed["replan_available"]
        replan = {"delay_reason": "time", "hours_per_week": 10, "deadline": (day + timedelta(days=15)).isoformat()}
        proposal = request(client, "POST", current + "/replan/preview", headers=headers, json=replan)
        assert request(client, "GET", current, headers=headers) == delayed
        request(client, "POST", current + "/replan/apply", 409,
                headers=headers, json={**replan, "preview_id": "x" * 64})
        applied = request(client, "POST", current + "/replan/apply", headers=headers,
                          json={**replan, "preview_id": proposal["preview_id"]})
        assert applied["completed_steps"] == 1
        assert not applied["replan_available"]
        assert request(client, "GET", "/onboarding", headers=headers)["hours_per_week"] == 10


def test_undecided_student_gets_foundation_steps(database_url):
    with start_client(database_url, 3) as client:
        headers, _ = sign_in(client)
        assert onboard(client, headers, career_id=None)["next_action"] == "specialization_discovery"
        assert request(client, "GET", "/skill-gap", headers=headers)["mode"] == "exploration"
        plan = request(client, "POST", "/roadmaps", headers=headers)
        assert plan["career_id"] is None
        with client.app.state.session_factory() as db:
            assert db.get(Skill, plan["focus_step"]["skill_id"]).is_current


def test_readiness_uses_the_signed_in_students_track_and_question_evidence(database_url):
    with start_client(database_url, 3) as client:
        unauthorized = request(client, "GET", "/readiness", 401)
        assert unauthorized["error"]["details"] == {}  # U-3: never null, on any endpoint
        headers, _ = sign_in(client)
        invalid = request(client, "GET", "/readiness?trackId=", 422, headers=headers)
        assert invalid["error"]["code"] == "validation_error"
        assert isinstance(invalid["error"]["details"]["fields"], list) and invalid["error"]["details"]["fields"]
        guidance = request(client, "GET", "/readiness", 409, headers=headers)
        assert guidance["error"]["code"] == "TRACK_SELECTION_REQUIRED"
        assert guidance["error"]["details"] == {
            "missing_prerequisites": ["track"],
            "next_step": "choose_or_explore_track",
        }
        # U-1: unknown track -> 404, inactive (legacy) track -> 409 TRACK_NOT_SUPPORTED
        unknown = request(client, "GET", "/readiness?trackId=no-such-track", 404, headers=headers)
        assert unknown["error"]["code"] == "TRACK_NOT_FOUND"
        assert unknown["error"]["details"] == {"track_id": "no-such-track"}
        inactive = request(client, "GET", "/readiness?trackId=game-development", 409, headers=headers)
        assert inactive["error"]["code"] == "TRACK_NOT_SUPPORTED"
        assert inactive["error"]["details"] == {"track_id": "game-development", "next_step": "choose_or_explore_track"}

        onboard(client, headers)
        guidance = request(client, "GET", "/readiness", 409, headers=headers)
        assert guidance["error"]["code"] == "NO_ASSESSMENT"
        details = guidance["error"]["details"]
        assert details["track_id"] == "backend" and details["next_step"] == "start_assessment"
        # aggregated, in the agreed order (D-C10); skill_data may follow if the student has no skill records yet
        assert details["missing_prerequisites"][:2] == ["assessment", "cv"]

        attempt = request(client, "POST", "/assessments", 201, headers=headers)
        path = f"/assessments/{attempt['id']}"
        answers = {"answers": [{"question_id": q["id"], "option_index": 0} for q in attempt["questions"]]}
        result = request(client, "POST", path + "/submit", headers=headers, json=answers)
        assert "question_results" not in result
        with client.app.state.session_factory() as db:
            for question in attempt["questions"]:
                stored = db.get(AssessmentQuestionResult, (attempt["id"], question["id"]))
                catalog = db.get(Question, question["id"])
                assert stored.question_level == catalog.level
                assert stored.is_correct == (catalog.correct_index == 0)

        # The engine is connected; without a stored CV score the student is sent to upload one.
        no_cv = request(client, "GET", "/readiness", 409, headers=headers)
        assert no_cv["error"]["code"] == "NO_CV_SCORE"
        assert no_cv["error"]["details"] == {
            "track_id": "backend", "missing_prerequisites": ["cv"], "next_step": "upload_cv"}
        other_track = request(client, "GET", "/readiness?trackId=frontend", 409, headers=headers)
        assert other_track["error"]["details"]["next_step"] == "start_assessment"
        other_student, _ = sign_in(client, "another@example.com")
        guidance = request(client, "GET", "/readiness?trackId=backend", 409, headers=other_student)
        assert guidance["error"]["details"]["next_step"] == "start_assessment"


def test_readiness_requires_new_evidence_for_a_legacy_assessment(database_url):
    with start_client(database_url, 2) as client:
        headers, _ = sign_in(client)
        onboard(client, headers)
        attempt = request(client, "POST", "/assessments", 201, headers=headers)
        path = f"/assessments/{attempt['id']}"
        answers = {"answers": [{"question_id": q["id"], "option_index": 0} for q in attempt["questions"]]}
        request(client, "POST", path + "/submit", headers=headers, json=answers)
    with start_client(database_url, 3) as client:
        request(client, "GET", path + "/result", headers=headers)
        guidance = request(client, "GET", "/readiness", 409, headers=headers)
        assert guidance["error"]["details"]["next_step"] == "start_assessment"
        assert "new assessment" in guidance["error"]["message"]


def test_taxonomy_upgrade_preserves_legacy_students_and_uses_active_career_questions(database_url):
    with start_client(database_url, 2) as client:
        headers, _ = sign_in(client)
        onboard(client, headers, "game-development")
        attempt = request(client, "POST", "/assessments", 201, headers=headers)
        assessment_path = f"/assessments/{attempt['id']}"
    with start_client(database_url, 3) as client:
        careers = request(client, "GET", "/careers", headers=headers)["items"]
        assert {career["id"] for career in careers} == {"backend", "frontend", "data_ai", "mobile", "devops_cloud"}
        assert len(request(client, "GET", "/skills", headers=headers)) == 56
        assert request(client, "GET", "/skills/resolve?name=http", headers=headers)["id"] == "http_web"
        assert request(client, "GET", "/onboarding", headers=headers)["career_id"] == "game-development"
        assert request(client, "GET", assessment_path, headers=headers)["questions"] == attempt["questions"]
        request(client, "POST", assessment_path + "/submit", headers=headers, json={
            "answers": [{"question_id": q["id"], "option_index": 0} for q in attempt["questions"]],
        })
        onboard(client, headers, "backend")
        guidance = request(client, "GET", "/readiness", 409, headers=headers)
        assert guidance["error"]["code"] == "NO_ASSESSMENT"
        attempt = request(client, "POST", "/assessments", 201, headers=headers)
        with (ROOT / "migrations/data/0005_aya_taxonomy/assessment_questions.csv").open(encoding="utf-8-sig", newline="") as file:
            backend_question_ids = [row["question_code"] for row in csv.DictReader(file) if row["career_code"] == "backend"]
        assert [q["id"] for q in attempt["questions"]] == backend_question_ids
        gap = request(client, "GET", "/skill-gap", headers=headers)
        assert gap["demand_source"] is None
        assert all(item["market_demand"] is None and item["requirement_type"] for item in gap["items"])
        with client.app.state.session_factory() as db:
            demand = db.get(CareerSkillDemand, ("backend", "python"))
            assert demand.demand_score is None and demand.source == "default"


def test_alternative_mobile_frameworks_count_as_one_requirement(database_url):
    with start_client(database_url, 3) as client:
        headers, _ = sign_in(client)
        student_id = request(client, "GET", "/auth/me", headers=headers)["id"]
        onboard(client, headers, "mobile")
        with client.app.state.session_factory() as db:
            db.add(StudentSkill(student_id=student_id, skill_id="react_native", level=2, assessment_level=2))
            db.commit()
        gap = request(client, "GET", "/skill-gap", headers=headers)
        group = [item for item in gap["items"] if item["alternative_group"] == "mobile_framework"]
        assert len(group) == 1 and group[0]["skill_id"] == "react_native" and group[0]["status"] == "met"
        assert set(group[0]["alternative_skill_ids"]) == {"flutter_dart", "android_kotlin"}
        plan = request(client, "POST", "/roadmaps", headers=headers)
        assert not ({step["skill_id"] for step in plan["steps"]} & {"flutter_dart", "android_kotlin"})


def test_alias_update_adds_new_aliases_and_drops_misleading_ones(database_url):
    with start_client(database_url, 3) as client:
        headers, _ = sign_in(client)
        assert request(client, "GET", "/skills/resolve", headers=headers, params={"name": "RAG"})["id"] == "nlp_basics"
        assert request(client, "GET", "/skills/resolve", headers=headers, params={"name": "EKS"})["id"] == "kubernetes"
        assert request(client, "GET", "/skills/resolve", headers=headers, params={"name": "Entity Framework"})["id"] == "orm"
        assert request(client, "GET", "/skills/resolve", headers=headers, params={"name": "Flutter Provider"})["id"] == "mobile_state_nav"
        for name in ("problem solving", "hive", "performance optimization", "charts", "provider"):
            request(client, "GET", "/skills/resolve", 404, headers=headers, params={"name": name})


def test_catalog_upgrade_keeps_existing_roadmap_steps_and_their_prerequisites(database_url):
    with start_client(database_url, 2) as client:
        headers, _ = sign_in(client)
        student_id = request(client, "GET", "/auth/me", headers=headers)["id"]
        onboard(client, headers)
    command.upgrade(Config(str(ROOT / "alembic.ini")), "0004_readiness_evidence")
    engine = create_engine(database_url)
    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO roadmaps (id, student_id, career_id, created_at) "
            "VALUES (42, :student, 'backend', CURRENT_TIMESTAMP)"
        ), {"student": student_id})
        conn.execute(text(
            "INSERT INTO roadmap_items (id, roadmap_id, skill_id, position, status, required_level, priority, target_date) "
            "VALUES (42, 42, 'fastapi', 1, 'completed', 2, 0.7, CURRENT_DATE)"
        ))
    engine.dispose()
    with start_client(database_url, 3) as client:
        step, = request(client, "GET", "/roadmaps/current", headers=headers)["steps"]
        assert (step["id"], step["required_level"], step["status"]) == (42, 2, "completed")
        assert "python" in step["prerequisite_ids"]
        assert "rest_api" not in step["prerequisite_ids"]


def answer_key():
    with (ROOT / "migrations/data/0005_aya_taxonomy/assessment_questions.csv").open(encoding="utf-8-sig", newline="") as file:
        return {row["question_code"]: "abcd".index(row["correct_option"]) for row in csv.DictReader(file)}


def test_readiness_scores_with_a_cv_score_and_ignores_roadmap_progress(database_url, monkeypatch):
    from app import readiness

    monkeypatch.setattr(readiness, "latest_cv_score", lambda _db, _student_id: 65)
    key = answer_key()
    with start_client(database_url, 3) as client:
        headers, _ = sign_in(client)
        onboard(client, headers)
        attempt = request(client, "POST", "/assessments", 201, headers=headers)
        answers = {"answers": [{"question_id": q["id"], "option_index": key[q["id"]]} for q in attempt["questions"]]}
        request(client, "POST", f"/assessments/{attempt['id']}/submit", headers=headers, json=answers)

        body = request(client, "GET", "/readiness", headers=headers)
        assert body["success"] is True
        data = body["data"]
        value = data["employability_score"]["value"]
        assert 0 <= value <= 100
        assert data["employability_score"]["display_text"] == f"Employability Score: {value}/100"
        assert data["score_type"] == "rule_based"
        assert data["general_model"] == {"method": "rule_based", "ml_component": "not_deployed"}
        assert data["components"]["assessment_score"] == 100.0
        assert data["components"]["cv_score"] == 65
        assert data["demand_source"] == "default"
        assert data["formula_version"] == "readiness-0.3"
        assert data["is_stale"] is False
        assert data["bias_fairness_statement"]["version"] == "bfs-0.3"

        # Q9 / D-C8: completing a roadmap step must not raise the Employability Score.
        step = request(client, "POST", "/roadmaps", headers=headers)["focus_step"]
        request(client, "PATCH", f"/roadmaps/current/steps/{step['id']}", headers=headers, json={"status": "completed"})
        assert request(client, "GET", "/readiness", headers=headers)["data"]["employability_score"]["value"] == value


def test_readiness_scores_a_student_who_answered_everything_wrong(database_url, monkeypatch):
    from app import readiness

    monkeypatch.setattr(readiness, "latest_cv_score", lambda _db, _student_id: 40)
    key = answer_key()
    with start_client(database_url, 3) as client:
        headers, _ = sign_in(client)
        onboard(client, headers)
        attempt = request(client, "POST", "/assessments", 201, headers=headers)
        answers = {"answers": [{"question_id": q["id"], "option_index": (key[q["id"]] + 1) % len(q["options"])}
                               for q in attempt["questions"]]}
        request(client, "POST", f"/assessments/{attempt['id']}/submit", headers=headers, json=answers)
        data = request(client, "GET", "/readiness", headers=headers)["data"]
        # Level-0 skill rows are evidence, not missing data (spec §1.4): a score, not NO_SKILL_DATA.
        assert data["components"]["assessment_score"] == 0.0
        assert data["components"]["skill_coverage"] == 0.0
        assert data["employability_score"]["value"] == 8  # 0.70 x (0.30 x 40) = 8.4 -> 8
