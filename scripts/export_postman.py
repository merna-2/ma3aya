"""Run from backend with python -m scripts.export_postman."""

import json
from copy import deepcopy
from http import HTTPStatus
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SOURCE = ROOT / "app"

TOKENS = """
pm.expect(data.access_token).to.be.a('string').and.not.empty;
pm.expect(data.refresh_token).to.be.a('string').and.not.empty;
pm.collectionVariables.set('access_token', data.access_token);
pm.collectionVariables.set('refresh_token', data.refresh_token);
"""
CHECKS = {
    "GET /health": "pm.expect(data.database).to.eql('ok');",
    "POST /auth/register": "pm.expect(data.email).to.eql(pm.collectionVariables.get('email'));",
    "POST /auth/login": TOKENS,
    "POST /auth/refresh": TOKENS,
    "GET /auth/me": "pm.expect(data.email).to.eql(pm.collectionVariables.get('email'));",
    "GET /careers": "pm.expect(data.items.map(item => item.id)).to.include('backend');",
    "GET /skills": "pm.expect(data.map(item => item.id)).to.include('react');",
    "GET /skills/resolve": "pm.expect(data.id).to.eql('react');",
    "PUT /onboarding": "pm.expect(data.career_id).to.eql('backend');",
    "GET /onboarding": "pm.expect(data.next_action).to.eql('diagnostic_assessment');",
    "POST /assessments": """
pm.collectionVariables.set('assessment_id', data.id);
pm.expect(data.questions).to.be.an('array').and.not.empty;
pm.expect(data.questions[0]).to.not.have.property('correct_index');
pm.collectionVariables.set('answers_json', JSON.stringify(
    data.questions.map(question => ({question_id: question.id, option_index: 0}))
));
""",
    "GET /assessments/{assessment_id}": """
pm.expect(String(data.id)).to.eql(String(pm.collectionVariables.get('assessment_id')));
pm.expect(data.questions).to.be.an('array').and.not.empty;
""",
    "POST /assessments/{assessment_id}/submit": "pm.expect(data.skill_levels).to.be.an('object');",
    "GET /assessments/{assessment_id}/result": "pm.expect(data.submitted_at).to.be.a('string');",
    "GET /skill-gap": "pm.expect(data.items).to.be.an('array').and.not.empty;",
    "POST /roadmaps": """
pm.expect(data.focus_step).to.be.an('object');
pm.collectionVariables.set('step_id', data.focus_step.id);
""",
    "GET /roadmaps/current": "pm.expect(data.steps.map(step => step.id)).to.include(Number(pm.collectionVariables.get('step_id')));",
    "PATCH /roadmaps/current/steps/{step_id}": "pm.expect(data.replan_available).to.eql(true);",
    "POST /roadmaps/current/replan/preview": """
pm.expect(data.preview_id).to.match(/^[a-f0-9]{64}$/);
pm.collectionVariables.set('preview_id', data.preview_id);
""",
    "POST /roadmaps/current/replan/apply": """
pm.expect(data.replan_available).to.eql(false);
pm.expect(data.focus_step).to.be.an('object');
pm.collectionVariables.set('step_id', data.focus_step.id);
""",
    "POST /auth/logout": """
pm.expect(pm.response.text()).to.eql('');
pm.collectionVariables.unset('access_token');
pm.collectionVariables.unset('refresh_token');
""",
}

PUBLIC = {"GET /health", "POST /auth/register", "POST /auth/login", "POST /auth/refresh"}


def event(listen, source):
    return {"listen": listen, "script": {"type": "text/javascript", "exec": source.strip().splitlines()}}


def tests(status, code):
    json_read = "const data = pm.response.json();\n" if status != 204 else ""
    return event("test", f"""
pm.test("HTTP {status}", function () {{
    pm.response.to.have.status({status});
}});
if (pm.response.code === {status}) {{
    pm.test("Response and workflow data", function () {{
        {json_read}{code.strip()}
    }});
}}
""")


def request_url(path, parameters, use_variables):
    query = []
    url = "{{base_url}}" + path
    for name, value in parameters.items():
        placeholder = "{" + name + "}"
        if placeholder in path:
            url = url.replace(placeholder, "{{" + name + "}}" if use_variables else str(value))
        else:
            query.append({"key": name, "value": str(value)})
    result = {"raw": url, "host": ["{{base_url}}"], "path": url.removeprefix("{{base_url}}/").split("/")}
    if query:
        result["query"] = query
        result["raw"] += "?" + "&".join(f"{item['key']}={item['value']}" for item in query)
    return result


def request_body(body):
    return {"mode": "raw", "raw": json.dumps(body, ensure_ascii=False, indent=2),
            "options": {"raw": {"language": "json"}}}


def request_item(entry, release):
    path = entry["path"]
    method = entry["method"]
    key = f"{method} {path.removeprefix('/api/v1')}"
    responses = entry["responses"]
    success = responses[0]["status"]
    sample = next(iter(entry["requests"].values()), None)
    request = {
        "method": method, "header": [], "description": entry["description"],
        "url": request_url(path, entry["parameters"], use_variables=True),
    }
    if key in PUBLIC:
        request["auth"] = {"type": "noauth"}
    scripts = []
    if sample is not None:
        body = deepcopy(sample)
        if key in {"POST /auth/login", "POST /auth/register"}:
            body.update(email="{{email}}", password="{{password}}")
        if key == "POST /auth/register":
            scripts.append(event("prerequest", """
const suffix = Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
pm.collectionVariables.set('email', 'student-' + suffix + '@example.com');
"""))
        if key == "POST /auth/refresh":
            body["refresh_token"] = "{{refresh_token}}"
        if key == "POST /assessments/{assessment_id}/submit":
            body["answers"] = "__ANSWERS_ARRAY__"
        if "/replan/" in path:
            body["deadline"] = "{{deadline}}"
        if path.endswith("/replan/preview"):
            scripts.append(event("prerequest", """
const date = new Date();
date.setUTCDate(date.getUTCDate() + 30);
pm.collectionVariables.set('deadline', date.toISOString().slice(0, 10));
"""))
        if path.endswith("/replan/apply"):
            body["preview_id"] = "{{preview_id}}"
        request["header"].append({"key": "Content-Type", "value": "application/json"})
        request["body"] = request_body(body)
        request["body"]["raw"] = request["body"]["raw"].replace('"__ANSWERS_ARRAY__"', "{{answers_json}}")

    condition = CHECKS[key]
    if key == "GET /health":
        condition += f"\npm.expect(data.release).to.eql({release});"
    scripts.append(tests(success, condition))

    saved_responses = []
    for case in responses:
        example_request = deepcopy(request)
        example_request["url"] = request_url(
            path, case.get("parameters", entry["parameters"]), use_variables=False,
        )
        example_input = case.get("request_body", sample)
        if example_input is not None:
            example_request["body"] = request_body(example_input)
        body = case["body"]
        if key == "GET /health":
            body = {**body, "release": release}
        status = case["status"]
        saved_responses.append({
            "name": case["name"], "originalRequest": example_request,
            "status": HTTPStatus(status).phrase, "code": status,
            "_postman_previewlanguage": "json" if body is not None else "text",
            "header": [{"key": "Content-Type", "value": "application/json"}] if body is not None else [],
            "cookie": [], "body": json.dumps(body, ensure_ascii=False, indent=2) if body is not None else "",
        })
    return {"name": f"{method} {path.removeprefix('/api/v1')} | {entry['title']}",
            "request": request, "event": scripts, "response": saved_responses}


def progress_completion(delay_request):
    complete = deepcopy(delay_request)
    complete["name"] = "PATCH step | إكمال الخطوة بعد إعادة التخطيط"
    complete["request"]["body"] = request_body({"status": "completed"})
    complete["response"] = []
    complete["event"] = [tests(200, "pm.expect(data.completed_steps).to.be.greaterThan(0);")]
    return complete


def export_collection(release, entries):
    schema = json.loads((DOCS / f"openapi-v{release}.json").read_text(encoding="utf-8"))
    items = [
        request_item(entry, release) for entry in entries
        if entry["method"].lower() in schema["paths"].get(entry["path"], {})
    ]
    if release == 3:
        delay = next(item for item in items if item["request"]["method"] == "PATCH")
        items.insert(-1, progress_completion(delay))
    variables = {
        "base_url": "http://127.0.0.1:8000", "email": "student@example.com", "password": "DemoPass123!",
        "access_token": "", "refresh_token": "",
    }
    if release >= 2:
        variables.update(assessment_id="", answers_json="[]")
    if release >= 3:
        variables.update(step_id="", deadline="", preview_id="")
    collection = {
        "info": {
            "name": f"Ma3aya Backend V{release} — API walkthrough",
            "description": "شغّل الإصدار المطابق، ثم Run collection بالترتيب. "
                           "الـ collection تنشئ حساب ديمو جديد وتربط المعرفات والتوكنات تلقائياً.",
            "schema": "https://schema.postman.com/json/collection/v2.1.0/collection.json",
        },
        "auth": {"type": "bearer", "bearer": [{"key": "token", "value": "{{access_token}}", "type": "string"}]},
        "variable": [{"key": key, "value": value, "type": "string"} for key, value in variables.items()],
        "item": items,
    }
    (DOCS / f"ma3aya-v{release}.postman_collection.json").write_text(
        json.dumps(collection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )


if __name__ == "__main__":
    for version in (1, 2, 3):
        filename = "api_examples.json" if version >= 3 else "api_examples_v2.json"
        loaded_entries = json.loads((SOURCE / filename).read_text(encoding="utf-8"))
        export_collection(version, loaded_entries)
