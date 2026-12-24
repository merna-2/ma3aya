"""The real journey with nothing stubbed: assessment -> CV upload (background analysis) -> readiness (Merna).

Other readiness tests monkeypatch latest_cv_score(); this one proves the pieces are connected, including
cv_source (D-C15) following the student's newest CV analysis.
"""

import re

from test_api import database_url, onboard, request, sign_in, start_client  # noqa: F401 (database_url is a fixture)
from test_cv_api import make_docx, upload


def test_assessment_then_cv_then_readiness_without_any_stub(database_url):
    with start_client(database_url, 3) as client:
        headers, _ = sign_in(client)
        onboard(client, headers)
        attempt = request(client, "POST", "/assessments", 201, headers=headers)
        answers = {"answers": [{"question_id": q["id"], "option_index": 0} for q in attempt["questions"]]}
        request(client, "POST", f"/assessments/{attempt['id']}/submit", headers=headers, json=answers)
        missing = request(client, "GET", "/readiness", 409, headers=headers)
        assert missing["error"]["code"] == "NO_CV_SCORE"

        upload(client, headers, make_docx())
        data = request(client, "GET", "/readiness", 200, headers=headers)["data"]
        score = data["employability_score"]
        assert 0 <= score["value"] <= 100 and score["display_text"] == f"Employability Score: {score['value']}/100"
        assert data["score_type"] == "rule_based" and data["general_model"]["ml_component"] == "not_deployed"
        assert data["components"]["cv_score"] is not None and data["bias_fairness_statement"]
        assert not re.search(r"%|chance|likely", score["display_text"], re.I)  # the score is never a hiring probability
        first = data["cv_source"]
        assert first is not None and first["analyzed_at"].endswith("Z")

        upload(client, headers, make_docx())
        newest = request(client, "GET", "/readiness", 200, headers=headers)["data"]["cv_source"]
        assert newest["cv_id"] > first["cv_id"]  # the score now comes from the newer analysis


def test_partial_cv_analysis_keeps_score_source_and_skills_from_last_scored_cv(database_url, monkeypatch):
    """N1 / D-C12 / C23: a newer DONE+partial analysis (no overall score) changes nothing in readiness."""
    import cv_analyzer.scoring as scoring

    with start_client(database_url, 3) as client:
        headers, _ = sign_in(client)
        onboard(client, headers)
        attempt = request(client, "POST", "/assessments", 201, headers=headers)
        answers = {"answers": [{"question_id": q["id"], "option_index": 0} for q in attempt["questions"]]}
        request(client, "POST", f"/assessments/{attempt['id']}/submit", headers=headers, json=answers)

        upload(client, headers, make_docx())
        before = request(client, "GET", "/readiness", 200, headers=headers)["data"]

        monkeypatch.setattr(scoring, "_speller", lambda: None)  # spelling not evaluated -> no overall score
        upload(client, headers, make_docx())
        after = request(client, "GET", "/readiness", 200, headers=headers)["data"]

        assert after["cv_source"] == before["cv_source"]
        assert after["components"] == before["components"]
        assert after["employability_score"] == before["employability_score"]
