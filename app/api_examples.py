import json
from pathlib import Path

from fastapi import FastAPI


def install_api_examples(app: FastAPI):
    """Use the same tested examples in Swagger and the exported OpenAPI files."""
    filename = "api_examples.json" if app.state.settings.release >= 3 else "api_examples_v2.json"
    examples = json.loads(Path(__file__).with_name(filename).read_text(encoding="utf-8"))
    original_openapi = app.openapi

    def openapi_with_examples():
        schema = original_openapi()
        for entry in examples:
            operation = schema["paths"].get(entry["path"], {}).get(entry["method"].lower())
            if operation is None:
                continue
            operation["summary"] = entry["title"]
            operation["description"] = entry["description"]
            for parameter in operation.get("parameters", []):
                name = parameter["name"]
                if name in entry["parameters"]:
                    parameter["example"] = entry["parameters"][name]
            if entry["requests"]:
                media = operation["requestBody"]["content"]["application/json"]
                media["examples"] = {
                    name: {"value": body} for name, body in entry["requests"].items()
                }
            for case in entry["responses"]:
                response = operation["responses"][str(case["status"])]
                if case["status"] == 204:
                    response["description"] = "تم إنهاء الجلسة. الاستجابة من غير JSON."
                    continue
                body = case["body"]
                if entry["path"] == "/health" and case["status"] == 200:
                    body = {**body, "release": app.state.settings.release}
                media = response["content"]["application/json"]
                media.setdefault("examples", {})[case["name"]] = {"value": body}
        return schema

    app.openapi = openapi_with_examples
