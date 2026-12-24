"""Capture a repeatable, local-only API walkthrough. Run from backend."""

import json
import os
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import create_app
from app.models import Question
from app.roadmap import today
from app.settings import Settings

ROOT = Path(__file__).resolve().parents[1]
BASE = "/api/v1"
LOGIN = {"email": "student@example.com", "password": "DemoPass123!"}
PROFILE = {
    "career_id": "backend", "academic_year": "first", "background": "beginner",
    "goal": "Build my first API", "market": "local", "mentor_tone": "friendly",
    "has_cv": False, "hours_per_week": 5, "language": "ar",
}


def run_walkthrough(client: TestClient):
    entries = []
    headers = {}

    def call(
        method, path, title, description, *, body=None, status=200, parameters=None,
        name="Success", sample_body=None, extra_bodies=None, existing=None,
    ):
        parameters = parameters or {}
        resolved = path.format(**parameters)
        query = {key: value for key, value in parameters.items() if "{" + key + "}" not in path}
        response = client.request(method, resolved, headers=headers, params=query, json=body)
        if response.status_code != status:
            raise RuntimeError(f"{method} {resolved}: expected {status}, got {response.status_code}: {response.text}")
        result = response.json() if response.content else None
        sample_result = result
        if isinstance(result, dict) and "access_token" in result:
            sample_result = {**result, "access_token": "<access_token>", "refresh_token": "<refresh_token>"}
        if isinstance(result, dict) and "preview_id" in result:
            sample_result = {**result, "preview_id": "a" * 64}
        if existing is None:
            requests = {} if body is None else {"Example": sample_body if sample_body is not None else body}
            requests.update(extra_bodies or {})
            existing = {
                "method": method, "path": path, "title": title, "description": description,
                "parameters": parameters, "requests": requests, "responses": [],
            }
            entries.append(existing)
        recorded_response = {"name": name, "status": status, "body": sample_result}
        if status >= 400:
            recorded_response["parameters"] = parameters
            recorded_response["request_body"] = body
        existing["responses"].append(recorded_response)
        return result

    def api(method, path, title, description, **kwargs):
        return call(method, BASE + path, title, description, **kwargs)

    call("GET", "/health", "حالة السيرفر وقاعدة البيانات",
         "مفيش body أو token. الرد فيه رقم نسخة التسليم وحالة الاتصال بقاعدة البيانات.")
    api("POST", "/auth/register", "إنشاء حساب طالب",
        "ابعت name وemail وباسورد من 8 إلى 128 حرف. خُد بيانات الحساب، وبعدها اعمل Login.",
        body={"name": "Test Student", **LOGIN}, status=201)
    api("POST", "/auth/register", "", "", body={"name": "Test Student", **LOGIN}, status=409,
        name="Email already registered", existing=entries[-1])
    tokens = api("POST", "/auth/login", "تسجيل دخول",
                 "ابعت email وpassword. خُد access_token واضغط Authorize في Swagger والصق قيمته. "
                 "احتفظ بقيمة refresh_token لطلب التجديد.",
                 body=LOGIN)
    api("POST", "/auth/login", "", "", body={**LOGIN, "password": "wrong-password"}, status=401,
        name="Wrong credentials", existing=entries[-1])
    tokens = api("POST", "/auth/refresh", "تجديد الـ JWT",
                 "ابعت refresh_token من Login أو آخر Refresh. استبدل التوكنين اللي معاك بالتوكنين الجديدين.",
                 body={"refresh_token": tokens["refresh_token"]}, sample_body={"refresh_token": "<refresh_token>"})
    headers["Authorization"] = f"Bearer {tokens['access_token']}"
    api("GET", "/auth/me", "بيانات حسابي",
        "حط access token في Authorization. مفيش body. بيرجع id وname وemail لنفس الحساب.")
    api("GET", "/careers", "المسارات المتاحة",
        "مفيش body. خُد id للمسار المطلوب وحطّه في career_id في الـ Onboarding.")
    api("GET", "/skills", "قائمة المهارات",
        "مفيش body. كل مهارة ليها id ثابت تقدر تستخدمه في العرض والربط بالنتائج.")
    api("GET", "/skills/resolve", "تحويل اسم بديل إلى Skill ID",
        "حط اسم المهارة أو اسمها البديل في query parameter اسمه name، زي React.js. مفيش body.",
        parameters={"name": "React.js"})
    api("GET", "/skills/resolve", "", "", parameters={"name": "unknown"}, status=404,
        name="Unknown skill", existing=entries[-1])
    api("PUT", "/onboarding", "حفظ اختيارات الطالب",
        "ابعت الحقول المبينة في المثال. career_id ييجي من Careers، أو null لو الطالب عايز يستكشف. "
        "hours_per_week من 1 لحد 60، وhas_cv اختياري وبيتحدد بـ true أو false.",
        body=PROFILE, extra_bodies={"Not sure yet": {**PROFILE, "career_id": None}})
    api("GET", "/onboarding", "قراءة اختيارات الطالب",
        "مفيش body. بيرجع آخر ملف محفوظ، مع next_action يحدد الخطوة التالية في الواجهة.")
    attempt = api("POST", "/assessments", "بدء تقييم تشخيصي",
                  "مفيش body. لازم يكون الـ Onboarding محفوظ. خُد id للمحاولة واعرض questions بنفس ترتيب الخيارات.",
                  status=201)
    attempt_vars = {"assessment_id": attempt["id"]}
    api("GET", "/assessments/{assessment_id}", "عرض أسئلة محاولة موجودة",
        "حط id اللي رجع من إنشاء الـ Assessment في الـ URL. مفيش body. الخيارات بتظهر من غير مفاتيح الإجابات.",
        parameters=attempt_vars)
    with client.app.state.session_factory() as db:
        answer_keys = dict(db.execute(select(Question.id, Question.correct_index)).all())
    answers = {"answers": [
        {"question_id": question["id"], "option_index": (answer_keys[question["id"]] + 1) % len(question["options"])}
        for question in attempt["questions"]
    ]}
    api("POST", "/assessments/{assessment_id}/submit", "تسليم إجابات التقييم",
        "حط assessment_id في الـ URL. ابعت إجابة واحدة لكل سؤال رجع في محاولتك. "
        "option_index يبدأ من 0. مثال Swagger مبني على مسار Backend وبنك البداية.",
        parameters=attempt_vars, body=answers)
    api("POST", "/assessments/{assessment_id}/submit", "", "", parameters=attempt_vars, body=answers,
        status=409, name="Already submitted", existing=entries[-1])
    api("GET", "/assessments/{assessment_id}/result", "قراءة نتيجة التقييم",
        "حط assessment_id في الـ URL. مفيش body. skill_levels بتربط كل skill ID بمستواه. "
        "لازم التقييم يتسلّم قبل الطلب ده.",
        parameters=attempt_vars)
    api("GET", "/skill-gap", "عرض المهارات الناقصة",
        "مفيش body. الـ API تستخدم المسار المحفوظ ومستويات الطالب. بص على missing وpartial وmet، "
        "والنتيجة مرتبة حسب priority.")
    plan = api("POST", "/roadmaps", "إنشاء خطة للطالب",
               "مفيش body. الـ API تقرأ المسار والمهارات والوقت المتاح من البيانات المحفوظة. "
               "كرر الطلب لو عايز تشوف نفس الخطة للمسار الحالي.")
    api("GET", "/roadmaps/current", "عرض الخطة والتقدم",
        "مفيش body. focus_step هي الخطوة المقترحة، وblocked_by بيحدد المهارات اللي لازم تخلص الأول.")
    step_vars = {"step_id": plan["focus_step"]["id"]}
    api("PATCH", "/roadmaps/current/steps/{step_id}", "تغيير حالة خطوة",
        "حط id من steps أو focus_step في الـ URL. ابعت status. delay_reason تستخدم مع delayed. "
        "إكمال الخطوة بيحدّث مستوى المهارة والـ Skill Gap.",
        parameters=step_vars, body={"status": "delayed", "delay_reason": "time"},
        extra_bodies={"Start": {"status": "in_progress"}, "Complete": {"status": "completed"},
                      "Pause": {"status": "not_started"}})
    delay = {
        "delay_reason": "time", "hours_per_week": 7, "deadline": (today() + timedelta(days=30)).isoformat(),
    }
    proposal = api("POST", "/roadmaps/current/replan/preview", "معاينة إعادة التخطيط",
                   "بعد تأخير خطوة، ابعت السبب والوقت الأسبوعي الجديد وdeadline مستقبلي بصيغة YYYY-MM-DD. "
                   "خُد preview_id واعرض المقترح للطالب قبل الحفظ.",
                   body=delay)
    api("POST", "/roadmaps/current/replan/apply", "اعتماد إعادة التخطيط",
        "بعد الموافقة، ابعت نفس delay_reason وhours_per_week وdeadline اللي بعتّها في Preview. "
        "ضيف preview_id اللي رجع لك. لو التاريخ في المثال عدى، اختار تاريخ جديد واعمل Preview تاني.",
        body={**delay, "preview_id": proposal["preview_id"]}, sample_body={**delay, "preview_id": "a" * 64})
    api("POST", "/auth/logout", "إلغاء جلسة تسجيل الدخول",
        "استخدم access token الحالي. مفيش body. نجاح العملية بيرجع 204 من غير JSON.",
        status=204)
    return entries


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        database_url = f"sqlite:///{Path(directory, 'examples.db').as_posix()}"
        os.environ["DATABASE_URL"] = database_url
        config = Config("alembic.ini")
        command.upgrade(config, "head")
        app = create_app(Settings(3, database_url, "local-demo-capture-secret-for-tests-only", []),
                         include_examples=False)
        with TestClient(app) as client:
            examples = run_walkthrough(client)
        app.state.session_factory.kw["bind"].dispose()
    target = ROOT / "app/api_examples.json"
    target.write_text(json.dumps(examples, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
