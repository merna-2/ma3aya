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
    return HEADINGS.get(first)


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
