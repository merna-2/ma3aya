import pytest

import cv_analyzer.scoring as S
from cv_analyzer.scoring import is_quantified, score_cv

FULL_CV = """Test Student
Cairo | test@example.com | github.com/test-student
Summary
Final-year student who builds backend services.
Education
B.Sc. Computer Science, Expected Jun 2027 | GPA: 3.4
Experience
Backend Intern — Example Co Jul 2026 – Sep 2026
Built 12 REST API endpoints for an inventory system
Reduced response time by 35% with database indexes
Projects
Todo API — FastAPI, Redis
Cut database reads by about 60% with caching
Skills
Python, FastAPI, PostgreSQL, Git, Docker
"""


def criterion(score, name):
    return next(c for c in score.breakdown if c.criterion == name)


def test_weights_follow_master_spec():
    assert S.WEIGHTS == {"github_link": 20, "quantified_achievements": 30, "spelling": 20,
                         "section_completeness": 30}


def test_complete_cv_scores_100():
    score = score_cv(FULL_CV)
    assert score.value == 100
    assert score.display_text == "CV Score: 100/100"
    assert score.feedback == []


# ------------------------------------------------------------------ GitHub (20)

@pytest.mark.parametrize("text, points", [
    ("github.com/test-student", 20),
    ("https://www.github.com/Test-Student/repo", 20),
    ("GitHub: github.com/features", 0),      # a GitHub page, not a profile
    ("gitlab.com/test-student", 0),          # spec says GitHub
    ("I use GitHub every day", 0),           # the word is not a link
])
def test_github(text, points):
    assert criterion(score_cv(text + "\n" + FULL_CV.split("\n", 2)[2]), "github_link").points == points


def test_github_from_hyperlink_only():
    text = FULL_CV.replace("github.com/test-student", "My GitHub")
    assert criterion(score_cv(text), "github_link").points == 0
    assert criterion(score_cv(text, links=["https://github.com/linked"]), "github_link").points == 20


# ------------------------------------------------------------------ Quantified achievements (30)

@pytest.mark.parametrize("line, expected", [
    ("Built 12 REST API endpoints", True),
    ("Reduced response time by 35%", True),
    ("Published with 1,000+ downloads", True),
    ("Achieved 3rd place in the CTF", True),
    ("Backend Intern — Example Co Jul 2026 – Sep 2026", False),   # dates
    ("Worked with ES6, S3 and F1 metrics", False),                # numbers inside names
    ("Graduated 2026 | GPA: 3.4", False),
    ("Built a chat app with React", False),
    ("Attended the 10th Annual Developer Conference", False),     # ordinal in a name
    ("Ranked 5th among university teams", True),
    ("Won 1st prize at the hackathon", True),
])
def test_is_quantified(line, expected):
    assert is_quantified(line) is expected


@pytest.mark.parametrize("lines, points", [(0, 0), (1, 10), (2, 20), (3, 30), (5, 30)])
def test_quantified_points(lines, points):
    body = "\n".join(f"Improved feature {chr(65 + i)} by {10 + i}%" for i in range(lines)) or "Built things"
    text = f"Summary\nStudent\nProjects\n{body}"
    assert criterion(score_cv(text), "quantified_achievements").points == points


# ------------------------------------------------------------------ Spelling (20)

def test_typos_are_found():
    text = FULL_CV.replace("builds backend services", "bulds backend servises with technal writting")
    result = criterion(score_cv(text), "spelling")
    assert result.details["misspelled"] == ["bulds", "servises", "technal", "writting"]
    assert result.points == 0


@pytest.mark.parametrize("typos, points", [(0, 20), (1, 15), (2, 10), (3, 5), (4, 0)])
def test_spelling_points(typos, points):
    words = " ".join(["recieve", "acheive", "seperate", "occured"][:typos])
    text = FULL_CV.replace("builds backend services", f"builds backend services {words}")
    assert criterion(score_cv(text), "spelling").points == points


def test_names_tools_and_tech_words_are_not_typos():
    text = FULL_CV.replace("builds backend services",
                           "built microservices, frontend dashboards and datasets at Lughah with Kubernetes "
                           "and pytorch, co-ordinated multi-skilled teams")
    assert criterion(score_cv(text), "spelling").details["misspelled"] == []


def test_lowercase_name_written_capitalised_elsewhere_is_not_a_typo():
    text = FULL_CV.replace("builds backend services", "builds backend services, based in benha")
    assert "benha" in criterion(score_cv(text), "spelling").details["misspelled"]
    text = text.replace("Summary", "Benha University\nSummary", 1)
    assert criterion(score_cv(text), "spelling").details["misspelled"] == []


def test_extraction_artifacts_are_not_typos():
    text = FULL_CV.replace("builds backend services", "studied at a nati onal university")
    assert criterion(score_cv(text), "spelling").details["misspelled"] == []


def test_ocr_text_gives_no_overall_score_by_default():
    score = score_cv(FULL_CV, extraction_method="ocr")
    assert score.value is None and score.evaluation == "partial" and score.display_text is None
    spelling = criterion(score, "spelling")
    assert spelling.status == "not_evaluated" and spelling.reason == "text_from_ocr" and spelling.points is None
    # the other criteria are still returned with their points (design CD-06)
    assert criterion(score, "github_link").points == 20
    assert score.error().to_dict()["code"] == "CV_SCORE_UNAVAILABLE"


def test_ocr_policy_apply(monkeypatch):
    monkeypatch.setattr(S, "OCR_SPELLING_POLICY", "apply")
    assert score_cv(FULL_CV, extraction_method="ocr").value == 100


def test_no_partial_score_without_spellchecker(monkeypatch):
    monkeypatch.setattr(S, "_speller", lambda: None)
    score = score_cv(FULL_CV)
    assert score.value is None
    assert criterion(score, "spelling").reason == "spell_checker_not_installed"
    assert all(f["criterion"] != "spelling" for f in score.feedback)   # no feedback on a criterion not evaluated


def test_complete_score_has_no_error():
    score = score_cv(FULL_CV)
    assert score.evaluation == "complete" and score.error() is None


# ------------------------------------------------------------------ Section completeness (30)

def test_missing_sections_cost_6_points_each():
    text = "Test Student\nProjects\nBuilt 3 apps\n"      # no contact, summary, education, skills
    result = criterion(score_cv(text), "section_completeness")
    assert result.points == 6
    assert result.details["missing"] == ["contact", "summary", "education", "skills"]


def test_projects_can_replace_experience():
    text = FULL_CV.replace("Experience\n", "Training\n")
    assert criterion(score_cv(text), "section_completeness").points == 30


def test_feedback_for_every_criterion_below_max():
    score = score_cv("Test Student\nSkills\nPython\nSummary\nI am a studnet")
    assert {f["criterion"] for f in score.feedback} == {
        "github_link", "quantified_achievements", "spelling", "section_completeness"}
    spelling = next(f for f in score.feedback if f["criterion"] == "spelling")
    assert spelling["code"] == "POSSIBLE_MISSPELLINGS" and spelling["params"] == {"words": ["studnet"]}
    assert "studnet" in spelling["message"]                  # English fallback only
    sections = next(f for f in score.feedback if f["criterion"] == "section_completeness")
    assert sections["params"]["sections"] == ["contact", "education", "experience_or_projects"]


def test_score_on_sample_cs_cvs():
    from pathlib import Path
    folder = Path(__file__).parent / "fixtures" / "cs_cvs"
    values = {p.stem: score_cv(p.read_text(encoding="utf-8")).value for p in sorted(folder.glob("*.txt"))}
    assert all(v >= 90 for v in values.values()), values   # ATS-style CVs: GitHub, numbers, all sections
    assert values["05_devops_cloud"] == 90                  # only 2 quantified lines
