import pytest

from cv_analyzer.sections import fuzzy_heading, heading_name, split_sections


@pytest.mark.parametrize("line, expected", [
    ("Education", "education"),
    ("EDUCATION AND QUALIFICATIONS", "education"),
    ("Work Experience", "experience"),
    ("Professional Experience:", "experience"),
    ("Projects (or Relevant Work)", "projects"),
    ("Technical Skills", "skills"),
    ("CERTIFICATION AND COURSES", "certifications"),
    ("Certifications and Training", "certifications"),
    ("Extracurricular Activities & Achievements", "activities"),
    ("Awards and Recognition", "achievements"),
    ("Career Objective", "summary"),
    ("PROFILE", "summary"),
    ("Personal Information", "contact"),
    ("1. Education", "education"),
    ("Training Courses", "training"),
    ("Publications", "publications"),
])
def test_headings_are_recognised(line, expected):
    assert heading_name(line) == expected


@pytest.mark.parametrize("line", [
    "Tools: Git, GitHub, Docker",                 # content after the colon
    "- Skills",                                   # a bullet, not a heading
    "Built 12 REST API endpoints for an internal inventory system",
    "Leadership",                                 # a soft skill, not a section
    "Project Presentation",
    "Research",
    "",
])
def test_non_headings_are_content(line):
    assert heading_name(line) is None


def test_split_sections_keeps_header_and_merges_repeats():
    text = "Test Student\nCairo | test@example.com\nSkills\nPython, Git\nProjects\nTodo API\nSkills\nDocker"
    sections = {s.name: s for s in split_sections(text)}
    assert sections["header"].lines == ["Test Student", "Cairo | test@example.com"]
    assert sections["skills"].lines == ["Python, Git", "Docker"]
    assert list(sections) == ["header", "skills", "projects"]


@pytest.mark.parametrize("line, expected, typos", [       # eval week 4 (E4): misspelled headings in capitals
    ("EDUCTION", "education", ["eduction"]),
    ("WORK HISTROY", "experience", ["histroy"]),
    ("PROJCTS", "projects", ["projcts"]),
    ("TECHNCAL SKILLS", "skills", ["techncal"]),
    ("PROFESSIONAL SUMARY", "summary", ["sumary"]),
    ("TRAINING & CERTIFCATIONS", "training", ["certifcations"]),
])
def test_misspelled_capital_headings(line, expected, typos):
    assert heading_name(line) == expected
    assert fuzzy_heading(line) == (expected, typos)


@pytest.mark.parametrize("line", ["SARA AHMED HASSAN", "OMAR ALI", "Eduction", "Projcts", "SKILS IN PYTHON",
                                  "AWS", "EDUCATION"])
def test_fuzzy_heading_needs_capitals_and_a_real_typo(line):
    assert fuzzy_heading(line) is None
