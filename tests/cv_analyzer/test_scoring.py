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
    ("gitlab.com/test-student", 20),         # R1: GitLab and Bitbucket count
    ("https://bitbucket.org/test_student/app", 20),
    ("gitlab.com/explore", 0),
    ("bitbucket.org/product", 0),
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


TYPO_CV = FULL_CV.replace("builds backend services", "bulds backend services with good writting")


def test_ocr_text_is_scored_like_any_text():
    """D20: a readable OCR file gets a full score; no rescaling of the other criteria."""
    score = score_cv(FULL_CV, extraction_method="ocr")
    assert score.value == 100 and score.evaluation == "complete"


def test_ocr_uncertain_words_are_not_typos():
    """D20: "bulds" was read with confidence < 85 (an OCR misread), "writting" clearly (a real typo)."""
    score = score_cv(TYPO_CV, extraction_method="ocr", ocr_uncertain_words=["bulds"])
    spelling = criterion(score, "spelling")
    assert spelling.details["misspelled"] == ["writting"] and spelling.points == 15
    assert score.value == 95                                  # 100 - 5 for one typo, nothing rescaled


def test_uncertain_words_only_apply_to_ocr_text():
    score = score_cv(TYPO_CV, extraction_method="text", ocr_uncertain_words=["bulds"])
    assert criterion(score, "spelling").details["misspelled"] == ["bulds", "writting"]


def test_hyphenated_word_with_an_uncertain_part_is_skipped():
    text = FULL_CV.replace("builds backend services", "builds backend services, self-mtivated")
    score = score_cv(text, extraction_method="ocr", ocr_uncertain_words=["mtivated"])
    assert criterion(score, "spelling").details["misspelled"] == []


def test_low_quality_ocr_has_no_overall_score():
    """D21: Spelling not_evaluated (ocr_low_quality) -> no overall score; the rest still comes back."""
    score = score_cv(FULL_CV, extraction_method="ocr", ocr_low_quality=True)
    assert score.value is None and score.evaluation == "partial" and score.display_text is None
    spelling = criterion(score, "spelling")
    assert spelling.status == "not_evaluated" and spelling.reason == "ocr_low_quality" and spelling.points is None
    assert criterion(score, "github_link").points == 20       # design CD-06
    error = score.error().to_dict()
    assert error["code"] == "CV_SCORE_UNAVAILABLE"
    assert error["reason"] == "ocr_low_quality"               # top level, for Salma's "upload a clearer copy"
    assert error["details"] == {"criterion": "spelling", "reason": "ocr_low_quality"}
    assert error["message"] == ("We couldn't read this file clearly enough to score it. Please upload a "
                                "clearer copy of your CV — a text-based PDF works best.")   # N9 (Merna)


def test_low_quality_flag_is_ignored_for_text_files():
    assert score_cv(FULL_CV, extraction_method="text", ocr_low_quality=True).value == 100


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


def test_screenshots_is_not_a_typo():          # false typo in eval week 4 (set A, CV-01)
    from cv_analyzer.sections import split_sections
    from cv_analyzer.scoring import misspelled_words
    sections = split_sections("Projects\n- Attached screenshots and a screenshot of each bug report.\n")
    assert misspelled_words(sections) == []


def _typos(text):
    from cv_analyzer.sections import split_sections
    from cv_analyzer.scoring import misspelled_words
    return misspelled_words(split_sections(text))


def test_misspelled_heading_counts_as_a_typo():        # E4: "EDUCTION" is still read as Education
    assert _typos("Ali\n\nEDUCTION\nB.Sc. Computer Science\n\nPROJECTS\n- Built an app.\n") == ["eduction"]


def test_first_word_of_a_bullet_is_checked():          # E4: "- Compleated training…" (M11 approved)
    text = "Ali\n\nEXPERIENCE\n- Compleated training in machine learning.\n- Recieved a certificate.\n"
    assert _typos(text) == ["compleated", "recieved"]


def test_a_name_at_the_start_of_a_bullet_is_not_a_typo():
    text = ("Ali\n\nSKILLS\nPython, Zeplin\n\nPROJECTS\n- Zeplin handoff files for a mobile app.\n"
            "- Benha University robotics club.\n- Built 3 dashboards.\n")
    assert "zeplin" not in _typos(text)
    assert "benha" not in _typos(text)                      # M11: next word capitalised -> a name


def test_accented_words_are_not_split_into_typos():    # E4: "Université Française d'Égypte"
    text = "Ali\n\nTRAINING\n- Completed a robotics course from Université Française d’Égypte.\n"
    assert _typos(text) == []


def test_the_rest_of_a_link_on_the_next_line_is_not_a_typo():     # E4
    text = "Ali\n\nTRAINING\nPolymer clay course\nhttps://www.example.gov.eg/ar-eg/Pages/\nexample-initiative initiative\n"
    assert _typos(text) == []


def test_a_summary_with_no_heading_is_checked():       # E5: the summary sat in the header
    text = ("Sara Ali\nsara@example.com | +20 100 000 0001\n"
            "I am a computer science student who likes to unocver insights in data and build models.\n"
            "\nSKILLS\nPython\n")
    assert _typos(text) == ["unocver"]


def test_a_contact_line_in_the_header_is_not_checked():
    text = "Sara Ali\nEl shorouk city, Cairo % 01000000001 @ sara@example.com\n\nSKILLS\nPython\n"
    assert _typos(text) == []


def test_a_word_split_at_the_end_of_a_line():          # E5: "manage-" / "ment"
    text = ("Ali\n\nSUMMARY\nStudent with experience in competitive programming and network manage-\n"
            "ment and fast decision-\nmaking skills, and good orgnaiz-\nation.\n")
    assert _typos(text) == ["orgnaization"]


def test_github_feedback_text_n10():                   # Merna, 2026-12-24
    from cv_analyzer.scoring import _FEEDBACK, _FEEDBACK_CODES
    assert _FEEDBACK["github_link"] == ("Add a link to your GitHub, GitLab or Bitbucket profile "
                                        "so reviewers can see your code.")
    assert _FEEDBACK_CODES["github_link"] == "GITHUB_LINK_MISSING"
