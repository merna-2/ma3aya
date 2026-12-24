"""Splits CV text into sections by recognising standard headings.

Text before the first heading is the "header" (name, title, contact line).
Heading names are matched against HEADINGS after normalisation; a heading such as
"Certifications and Courses" falls back to its first part ("certifications").
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

HEADER = "header"

# normalized heading text -> canonical section name
HEADINGS: dict[str, str] = {}
_GROUPS = {
    "summary": ["summary", "professional summary", "profile", "professional profile", "about", "about me",
                "career objective", "objective", "personal statement", "career summary"],
    "contact": ["contact", "contact information", "contact info", "contact details", "personal information",
                "personal details", "personal info"],
    "education": ["education", "academic background", "education and qualifications", "qualifications",
                  "academic qualifications"],
    "experience": ["experience", "work experience", "professional experience", "employment", "employment history",
                   "work history", "internships", "relevant experience", "relevant work"],
    "projects": ["projects", "personal projects", "academic projects", "key projects", "graduation project"],
    "skills": ["skills", "technical skills", "soft skills", "core skills", "key skills", "skills and abilities",
               "competencies", "tech stack"],
    "certifications": ["certifications", "certification", "certificates", "licenses", "courses and certificates",
                       "certifications and licenses"],
    "training": ["training", "trainings", "courses", "training courses", "workshops"],
    "achievements": ["achievements", "awards", "honors", "honours", "awards and recognition", "accomplishments"],
    "activities": ["activities", "extracurricular activities", "student activities", "volunteering",
                   "volunteer experience", "extracurricular"],
    "languages": ["languages", "language"],
    "publications": ["publications"],
    "other": ["additional information", "interests", "hobbies", "references"],
}
for _name, _variants in _GROUPS.items():
    for _variant in _variants:
        HEADINGS[_variant] = _name

MAX_HEADING_CHARS = 50
MAX_HEADING_WORDS = 6
# A misspelled heading in capitals ("EDUCTION", "WORK HISTROY") is still a heading (eval week 4, E4).
FUZZY_HEADING_MAX_WORDS = 4
_HEADING_WORDS = sorted({w for v in HEADINGS for w in v.split() if len(w) >= 4 and w != "and"})


def _edit_distance(a: str, b: str) -> int:
    """Damerau-Levenshtein distance (adjacent swaps count as one edit)."""
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[len(a)][len(b)]


def _closest_heading_word(word: str) -> str | None:
    if word in _HEADING_WORDS or word == "and":
        return word
    limit = 2 if len(word) >= 8 else 1
    if len(word) < 4:
        return None
    scored = [(_edit_distance(word, w), w) for w in _HEADING_WORDS
              if w[0] == word[0] and abs(len(w) - len(word)) <= limit]
    scored = [(d, w) for d, w in scored if d <= limit]
    if not scored:
        return None
    best = min(d for d, _ in scored)
    closest = [w for d, w in scored if d == best]
    return closest[0] if len(closest) == 1 else None        # a tie is too unsure to call


def fuzzy_heading(line: str) -> tuple[str, list[str]] | None:
    """(canonical name, misspelled words) for a heading in capitals with small typos, else None.
    Only all-capital lines of up to FUZZY_HEADING_MAX_WORDS words, and every word must be close to
    exactly one heading word, so names and content lines never match."""
    raw = line.strip().rstrip(":").strip()
    letters = re.sub(r"[^A-Za-z]", "", raw)
    if not letters or not letters.isupper() or len(raw) > MAX_HEADING_CHARS:
        return None
    words = re.sub(r"[^a-z ]", " ", raw.lower().replace("&", " and ")).split()
    if not words or len(words) > FUZZY_HEADING_MAX_WORDS:
        return None
    fixed = [_closest_heading_word(w) for w in words]
    if None in fixed:
        return None
    phrase = " ".join(fixed)
    name = HEADINGS.get(phrase) or HEADINGS.get(phrase.split(" and ")[0].strip())
    typos = [w for w, f in zip(words, fixed) if w != f]
    return (name, typos) if name and typos else None


@dataclass
class Section:
    name: str                 # canonical name, e.g. "experience"
    heading: str | None       # heading as written in the CV (None for the header)
    lines: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


def heading_name(line: str) -> str | None:
    """Canonical section name if `line` is a section heading, else None."""
    raw = line.strip()
    if not raw or len(raw) > MAX_HEADING_CHARS or raw.startswith("- "):
        return None
    if ":" in raw and raw.split(":", 1)[1].strip():
        return None                                   # "Tools: Git, Docker" is content, not a heading
    text = raw.lower().rstrip(":").strip()
    text = re.sub(r"^\d+[.)]\s*", "", text)           # "1. Education"
    text = re.sub(r"\(.*?\)", " ", text)              # "Projects (or Relevant Work)"
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z ]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text or len(text.split()) > MAX_HEADING_WORDS:
        return None
    if text in HEADINGS:
        return HEADINGS[text]
    first = text.split(" and ")[0].strip()            # "Certification and Courses" -> "certification"
    if first in HEADINGS:
        return HEADINGS[first]
    fuzzy = fuzzy_heading(raw)
    return fuzzy[0] if fuzzy else None


def split_sections(text: str) -> list[Section]:
    """Sections in order of first appearance; repeated headings are merged into one section."""
    sections: dict[str, Section] = {HEADER: Section(HEADER, None)}
    current = sections[HEADER]
    for line in text.split("\n"):
        name = heading_name(line)
        if name:
            current = sections.setdefault(name, Section(name, line.strip().rstrip(":")))
            continue
        if line.strip():
            current.lines.append(line.strip())
    return [s for s in sections.values() if s.lines or s.name != HEADER]
