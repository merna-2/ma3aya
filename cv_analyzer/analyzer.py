"""CVAnalyzer (Stage 2): sections + skills mapped to Canonical Skill IDs + unmatched terms.

    analyze_text(text) -> CVAnalysis
    analyze_file(data, filename) -> CVAnalysis      # extraction (Stage 1) + analysis

Unknown terms are reported in `unmatched_terms` and are never guessed into a skill
(Tracker, week 2). The CV Score (Stage 3) is not part of this module yet.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import Callable

from cv_analyzer.config import DEFAULT_CONFIG, ExtractionConfig
from cv_analyzer.extraction import ExtractionResult, extract_text
from cv_analyzer.normalizer import SkillNormalizer
from cv_analyzer.scoring import score_cv
from cv_analyzer.sections import HEADER, Section, split_sections
from cv_analyzer.taxonomy import Taxonomy

ANALYZER_VERSION = "cv-0.4"

# Status names follow the approved sequence diagram (SEQ 2) and design B-06: PROCESSING -> DONE | FAILED.
STATUS_DONE = "DONE"
STATUS_FAILED = "FAILED"
# Steps inside PROCESSING (design B-06). analyze_file reports them through `on_step`.
STEPS = ("file_received", "text_extracted", "detecting_skills", "evaluating_criteria")

# DECIDED — N1 (Merna, 2026-12-16; readiness spec D-C12): when a criterion is not evaluated (no overall
#   score) the analysis is DONE with a partial evaluation (RC3-a + design CD-06), not FAILED. Readiness skips
#   it and keeps using the latest analysis that has an overall score. "failed" (old D2) is kept as an option.
PARTIAL_POLICY = "partial"

# Aya (2026-12-16): the generic term "state management" belongs to mobile_state_nav, not the frontend
# skill, when the CV has a mobile framework and no React/JavaScript.
MOBILE_SKILLS = frozenset({"flutter_dart", "react_native", "android_kotlin"})
WEB_SKILLS = frozenset({"react", "javascript"})
GENERIC_STATE_TERMS = frozenset({"state management"})

# DECIDED — Q2 (Merna, 2026-12-15; readiness spec §1.5): a skill only listed/mentioned is level 1; a
# skill used in Projects/Experience/Publications is level 2. The CV never gives level 3 (assessment does).
# `found_in` is kept in the output so the rule can change later without re-analysing.
APPLIED_SECTIONS = frozenset({"experience", "projects", "publications"})
LEVEL_MENTIONED = 1
LEVEL_APPLIED = 2

# Sections whose lines are read as skill lists (ambiguous terms allowed, unmatched terms reported).
LIST_SECTIONS = frozenset({"skills"})
# Sections where a "Title — tech, tech" line is a tech-stack list.
STACK_SECTIONS = frozenset({"projects", "experience", "training"})
# Sections that never contain skills.
SKIPPED_SECTIONS = frozenset({"languages", "contact"})

_STACK_SEPARATORS = (" — ", " – ", " | ", " - ")
_URL_OR_EMAIL = re.compile(r"\S+@\S+|(?:https?://|www\.)\S+|\b[\w.-]+\.(?:com|io|dev|net|org|co)/\S*", re.I)
# A label right before a link ("GitHub: github.com/x") names the link, it is not a skill (eval week 4).
_LINK_LABEL = re.compile(
    r"\b(?:github|gitlab|bitbucket|linkedin|kaggle|portfolio|website)\s*[:\-–|]?\s*"
    r"(?=(?:https?://|www\.)\S|[\w.-]+\.(?:com|io|dev|net|org|co)/)", re.I)
_QUALIFIERS = {"basic", "basics", "beginner", "intermediate", "advanced", "expert", "proficient", "good",
               "very good", "fluent", "native", "professional", "familiar", "working knowledge"}
_SPOKEN_LANGUAGES = {"arabic", "english", "french", "german", "spanish", "italian", "turkish", "chinese",
                     "japanese", "russian", "korean", "portuguese"}
_CEFR = re.compile(r"^(?:[abc][12]|ielts.*|toefl.*)$", re.I)
MAX_ITEM_WORDS = 4
_DATE = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{4}\b|\b(?:19|20)\d{2}\s*[-–]\s*(?:(?:19|20)\d{2}|present)\b|\bpresent\b", re.I)


@dataclass
class SkillFound:
    skill_code: str
    skill_name: str
    category: str
    level: int
    found_in: list[str]
    matched_terms: list[str]


@dataclass
class CVAnalysis:
    status: str                           # "DONE" | "FAILED" (see PARTIAL_POLICY)
    sections_found: list[str]
    skills: list[SkillFound]
    unmatched_terms: list[str]
    links: list[str] = field(default_factory=list)
    cv_score: dict | None = None          # always present: value (None if partial) + every criterion
    cv_score_error: dict | None = None    # set when cv_score.value is None, e.g. {"code": "CV_SCORE_UNAVAILABLE", ...}
    evaluation: str = "complete"          # "complete" | "partial" (design CD-06)
    extraction: dict | None = None
    analyzer_version: str = ANALYZER_VERSION

    @property
    def skill_codes(self) -> set[str]:
        return {s.skill_code for s in self.skills}

    def to_dict(self) -> dict:
        return asdict(self)


@lru_cache(maxsize=1)
def default_normalizer() -> SkillNormalizer:
    return SkillNormalizer(Taxonomy.load())


def analyze_file(data: bytes, filename: str, config: ExtractionConfig = DEFAULT_CONFIG,
                 normalizer: SkillNormalizer | None = None,
                 on_step: Callable[[str], None] | None = None) -> CVAnalysis:
    """`on_step(step)` is called as each step of STEPS starts, so a background job can expose it."""
    step = on_step or (lambda _: None)
    step("file_received")
    extraction = extract_text(data, filename, config)
    step("text_extracted")
    return analyze_text(extraction.text, normalizer, extraction, on_step=on_step)


def analyze_text(text: str, normalizer: SkillNormalizer | None = None,
                 extraction: ExtractionResult | None = None,
                 on_step: Callable[[str], None] | None = None) -> CVAnalysis:
    step = on_step or (lambda _: None)
    normalizer = normalizer or default_normalizer()
    step("detecting_skills")
    sections = split_sections(text)

    hits: dict[str, dict] = {}            # skill_code -> {"sections": [...], "terms": [...]}
    unmatched: dict[str, str] = {}        # lowercase -> first spelling

    def record(code: str, section: str, term: str) -> None:
        entry = hits.setdefault(code, {"sections": [], "terms": []})
        if section not in entry["sections"]:
            entry["sections"].append(section)
        if term.lower() not in (t.lower() for t in entry["terms"]):
            entry["terms"].append(term)

    for section in sections:
        if section.name in SKIPPED_SECTIONS:
            continue
        for line in section.lines:
            line = _URL_OR_EMAIL.sub(" ", _LINK_LABEL.sub(" ", line))
            title, items = _list_items(line, section, normalizer)
            if items is None:
                for m in normalizer.find(line):
                    record(m.skill_code, section.name, m.term)
                continue
            for m in normalizer.find(title):          # "Machine Learning Intern — ..." title part
                record(m.skill_code, section.name, m.term)
            for item in items:
                found = []
                for variant in item.variants:
                    found = normalizer.find(variant, list_context=True)
                    if found:
                        break
                for m in found:
                    record(m.skill_code, section.name, m.term)
                if not found and _is_candidate_term(item.report):
                    unmatched.setdefault(item.report.lower(), item.report)

    _apply_mobile_state_rule(hits)

    skills = []
    for code, entry in hits.items():
        skill = normalizer.taxonomy.skills[code]
        applied = any(s in APPLIED_SECTIONS for s in entry["sections"])
        skills.append(SkillFound(
            skill_code=code,
            skill_name=skill.name,
            category=skill.category,
            level=LEVEL_APPLIED if applied else LEVEL_MENTIONED,
            found_in=entry["sections"],
            matched_terms=entry["terms"],
        ))
    skills.sort(key=lambda s: (-s.level, s.skill_code))

    links = list(extraction.links) if extraction else []
    step("evaluating_criteria")
    quality = (extraction.ocr_quality or {}) if extraction else {}
    score = score_cv(text, links, extraction.method if extraction else "text", sections,
                     ocr_uncertain_words=extraction.ocr_uncertain_words if extraction else (),
                     ocr_low_quality=bool(quality.get("low_quality")))
    error = score.error()
    status = STATUS_FAILED if error and PARTIAL_POLICY == "failed" else STATUS_DONE

    return CVAnalysis(
        status=status,
        evaluation=score.evaluation,
        sections_found=[s.name for s in sections if s.name != HEADER],
        skills=skills,
        unmatched_terms=list(unmatched.values()),
        links=links,
        cv_score=score.to_dict(),
        cv_score_error=error.to_dict() if error else None,
        extraction=extraction.to_dict() if extraction else None,
    )


def _apply_mobile_state_rule(hits: dict[str, dict]) -> None:
    """Move a generic "state management" hit to mobile_state_nav for a mobile CV (Aya, 2026-12-16)."""
    entry = hits.get("state_management")
    if not entry or not (MOBILE_SKILLS & hits.keys()) or (WEB_SKILLS & hits.keys()):
        return
    if any(t.lower() not in GENERIC_STATE_TERMS for t in entry["terms"]):
        return                                   # e.g. "Redux" is a web skill whatever else is in the CV
    target = hits.setdefault("mobile_state_nav", {"sections": [], "terms": []})
    for section in entry["sections"]:
        if section not in target["sections"]:
            target["sections"].append(section)
    for term in entry["terms"]:
        if term.lower() not in (t.lower() for t in target["terms"]):
            target["terms"].append(term)
    del hits["state_management"]


def _list_items(line: str, section: Section, normalizer: SkillNormalizer) -> tuple[str, "list[_Item] | None"]:
    """(title, items) if the line is a skill list, else (line, None): the line is then free text.

    In the Skills section every line is read as a list. In Projects/Experience/Training only a
    "Title — tech, tech" line is, and only when at least one item is a known skill and the line has
    no dates, so "Backend Intern — Nexa Software, Cairo, Egypt Jul 2026" stays free text.
    """
    body = line.strip().lstrip("-").strip()
    title = ""
    if section.name in STACK_SECTIONS:
        if _DATE.search(body):
            return line, None
        for sep in _STACK_SEPARATORS:
            if sep in body:
                title, body = body.rsplit(sep, 1)
                break
        else:
            return line, None
    elif section.name not in LIST_SECTIONS:
        return line, None

    if ":" in body:
        label, rest = body.split(":", 1)
        if len(label.split()) <= 5 and rest.strip():
            body = rest
    items = _split_items(body)
    if not items:
        return line, None
    short = sum(1 for i in items if len(i.report.split()) <= MAX_ITEM_WORDS + 2)
    if short < 0.6 * len(items):
        return line, None                           # a sentence, not a list
    if section.name in STACK_SECTIONS:
        if len(items) < 2 or not any(normalizer.find(v, list_context=True) for i in items for v in i.variants):
            return line, None
    return title, items


@dataclass
class _Item:
    variants: list[str]     # spellings to try, most specific first
    report: str             # how it is reported in unmatched_terms


def _split_items(body: str) -> list[_Item]:
    """Split a skill list into items. Parentheses get special care:
    "Amazon Web Services (AWS)"   -> one item, either spelling may match
    "GraphQL (basic)"             -> "GraphQL" (the qualifier is dropped)
    "Firebase (Auth, Firestore)"  -> "Firebase", then "Firebase Auth" / "Auth", "Firebase Firestore" / "Firestore"
    """
    items: list[_Item] = []
    pos = 0
    for m in re.finditer(r"([^(),;|\u2022]*)\(([^()]*)\)", body):
        items += [_Item([p], p) for p in _plain_parts(body[pos:m.start()])]
        prefix, inner = _clean(m.group(1)), [_clean(x) for x in re.split(r"[,;|]", m.group(2))]
        inner = [x for x in inner if x and x.lower() not in _QUALIFIERS]
        if prefix and len(inner) == 1:
            items.append(_Item([prefix, inner[0]], f"{prefix} ({inner[0]})"))
        else:
            if prefix:
                items.append(_Item([prefix], prefix))
            items += [_Item([f"{prefix} {x}", x] if prefix else [x], x) for x in inner]
        pos = m.end()
    items += [_Item([p], p) for p in _plain_parts(body[pos:])]
    return [i for i in items if i.report]


def _plain_parts(text: str) -> list[str]:
    parts = re.split(r"[,;|\u2022\[\]()]|\s+/\s+", text)
    return [p for p in (_clean(x) for x in parts) if p]


def _clean(text: str) -> str:
    return text.strip(" .-:\u2022*\t")


def _is_candidate_term(item: str) -> bool:
    text = item.strip().lower()
    if not re.search(r"[a-z]", text) or len(text.split()) > MAX_ITEM_WORDS:
        return False
    if text in _QUALIFIERS or text in _SPOKEN_LANGUAGES or _CEFR.match(text):
        return False
    if re.fullmatch(r"[\d\s./+-]+", text) or _DATE.search(text):
        return False
    return True
