import json
import sys
from pathlib import Path

import pytest

from cv_analyzer.analyzer import analyze_file, analyze_text

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate_skills import evaluate  # noqa: E402

FIXTURES = ROOT / "tests" / "cv_analyzer" / "fixtures" / "cs_cvs"


def skills(analysis):
    return {s.skill_code: s for s in analysis.skills}


# ------------------------------------------------------------------ accuracy on labelled CVs

def test_accuracy_on_sample_cs_cvs_does_not_regress():
    result = evaluate()
    assert result["precision"] >= 0.95, result
    assert result["recall"] >= 0.90, result


def test_every_known_miss_is_documented():
    expected = json.loads((FIXTURES / "expected.json").read_text(encoding="utf-8"))
    for row in evaluate()["rows"]:
        undocumented = set(row["missed"]) - set(expected[row["cv"]]["gaps"])
        assert not undocumented, f"{row['cv']}: new misses {undocumented}"


# ------------------------------------------------------------------ behaviour

CV = """Test Student
Backend Developer (Node.js) | github.com/test-student | test@example.com
Summary
Student who enjoys building APIs and took a rest after exams.
Experience
Backend Intern — Example Co, Cairo, Egypt Jul 2026 – Sep 2026
Built REST APIs with FastAPI and PostgreSQL
Projects
Todo API — FastAPI, Redis, Docker
Skills
Languages: Python, Java, C++
Tools: Git, Postman, Firebase (Firestore, Cloud Messaging)
Cloud: Amazon Web Services (AWS)
Languages
English (Fluent), Arabic (Native)
"""


@pytest.fixture(scope="module")
def analysis():
    return analyze_text(CV)


def test_sections(analysis):
    assert analysis.sections_found == ["summary", "experience", "projects", "skills", "languages"]


def test_level_follows_where_the_skill_was_used(analysis):
    found = skills(analysis)
    assert found["fastapi"].level == 2 and found["fastapi"].found_in == ["experience", "projects"]
    assert found["python"].level == 1 and found["python"].found_in == ["skills"]
    assert found["nodejs_express"].found_in == ["header"]


def test_skills_from_lists_and_parentheses(analysis):
    found = skills(analysis)
    assert "mongodb_nosql" in found          # "Firebase (Firestore)" -> "Firebase Firestore"
    assert "push_notifications" in found     # "Firebase (Cloud Messaging)" -> "Firebase Cloud Messaging"
    assert found["cloud_basics"].matched_terms == ["Amazon Web Services"]


def test_links_and_emails_are_not_skills(analysis):
    assert "git" in skills(analysis)                            # from "Tools: Git"
    assert skills(analysis)["git"].found_in == ["skills"]      # not from github.com/... in the header


@pytest.mark.parametrize("header", [
    "GitHub: github.com/sara-dev", "GitHub - https://github.com/sara-dev", "Github | github.com/sara-dev",
    "LinkedIn: linkedin.com/in/sara | GitHub: github.com/sara-dev",
])
def test_a_link_label_is_not_a_skill(header):
    text = f"Sara Ali\n{header}\n\nSkills\nPython, SQL\n\nProjects\n- Built a REST API in Python.\n"
    found = {s.skill_code for s in analyze_text(text).skills}
    assert "git" not in found and {"python", "sql"} <= found


def test_github_as_a_word_still_counts():
    text = "Sara Ali\n\nSkills\nGit & GitHub\n\nProjects\n- Published the code on GitHub.\n"
    assert "git" in {s.skill_code for s in analyze_text(text).skills}


def test_ambiguous_word_in_a_sentence_is_ignored(analysis):
    assert "rest_api" in skills(analysis)
    assert "summary" not in skills(analysis)["rest_api"].found_in   # "took a rest" is not REST


def test_unmatched_terms(analysis):
    assert analysis.unmatched_terms == ["Java", "C++", "Firebase"]      # Postman -> rest_api (Aya, v2)


def test_job_title_line_is_not_a_tech_stack(analysis):
    assert "Example Co" not in analysis.unmatched_terms
    assert "Cairo" not in analysis.unmatched_terms


def test_spoken_languages_are_not_skills_or_unmatched(analysis):
    assert not {"English", "Arabic", "Fluent"} & set(analysis.unmatched_terms)


def test_deterministic():
    assert analyze_text(CV) == analyze_text(CV)


def test_analyze_file_runs_extraction_first(cv_docx):
    analysis = analyze_file(cv_docx, "cv.docx")
    assert analysis.extraction["file_type"] == "docx"
    assert {"python", "docker", "git"} <= analysis.skill_codes
    assert "https://github.com/docx-student" in analysis.links


def test_status_done_with_score(analysis):
    assert analysis.status == "DONE" and analysis.evaluation == "complete"
    assert isinstance(analysis.cv_score["value"], int) and analysis.cv_score_error is None


def test_status_without_overall_score_follows_policy(monkeypatch):
    import cv_analyzer.analyzer as A
    import cv_analyzer.scoring as S
    monkeypatch.setattr(S, "_speller", lambda: None)
    partial = analyze_text(CV)                                   # N1 / D-C12 (default): DONE + partial
    assert partial.status == "DONE" and partial.evaluation == "partial"
    assert partial.cv_score["value"] is None
    assert partial.cv_score_error["code"] == "CV_SCORE_UNAVAILABLE"
    monkeypatch.setattr(A, "PARTIAL_POLICY", "failed")           # old D2, still supported
    failed = analyze_text(CV)
    assert failed.status == "FAILED" and failed.evaluation == "partial"
    assert [c["status"] for c in partial.cv_score["breakdown"]].count("not_evaluated") == 1


def test_steps_are_reported_in_order(cv_docx):
    steps = []
    analyze_file(cv_docx, "cv.docx", on_step=steps.append)
    assert steps == ["file_received", "text_extracted", "detecting_skills", "evaluating_criteria"]


MOBILE_CV = """Skills
Flutter, Dart, State management, Git
"""


def test_state_management_goes_to_mobile_for_a_mobile_cv():
    found = skills(analyze_text(MOBILE_CV))
    assert "mobile_state_nav" in found and "state_management" not in found


def test_state_management_stays_frontend_for_a_web_cv():
    found = skills(analyze_text(MOBILE_CV + "React, JavaScript\n"))
    assert "state_management" in found and "mobile_state_nav" not in found


def test_redux_stays_frontend_even_on_a_mobile_cv():
    found = skills(analyze_text("Skills\nFlutter, Redux\n"))
    assert "state_management" in found
