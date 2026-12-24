"""CV Score (Stage 3) — DRAFT rubric, see docs/cv_score_rubric.md.

Master spec §4.1 fixes the four criteria and their weights (GitHub 20, Quantified Achievements 30,
Spelling 20, Section Completeness 30). How points are given *inside* each criterion is not in the
spec: those rules are PROVISIONAL and wait for team approval.

No partial score (Tracker, week 2): if any criterion cannot be computed, there is no overall value.
Every criterion is still returned on its own: evaluated with its points, or "not_evaluated" with a
reason code, so the UI can show "Not evaluated — [reason]" (design CD-06, decision RC3-a).
Whether such an analysis counts as FAILED (D2) or DONE/partial (RC3-a) is decided in analyzer.py.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

from cv_analyzer.sections import HEADER, Section, fuzzy_heading, split_sections
from cv_analyzer.taxonomy import Taxonomy

SCORING_VERSION = "cv-score-0.5-draft"

WEIGHTS = {  # master spec §4.1 — fixed
    "github_link": 20,
    "quantified_achievements": 30,
    "spelling": 20,
    "section_completeness": 30,
}
assert sum(WEIGHTS.values()) == 100

# ---- PROVISIONAL rules (docs/cv_score_rubric.md) -------------------------------------------
QUANTIFIED_POINTS = {0: 0, 1: 10, 2: 20}            # 3 or more quantified lines -> 30
QUANTIFIED_SECTIONS = ("experience", "projects", "achievements", "activities", "training", "publications")
SPELLING_POINTS = {0: 20, 1: 15, 2: 10, 3: 5}       # 4 or more distinct misspelled words -> 0
SECTION_ITEMS = ("contact", "summary", "education", "skills", "experience_or_projects")   # 6 points each
# Spelling on OCR text (SUP-5, Merna 2026-12-22; replaces P2/D4):
#   D20 — only words the OCR read with confidence >= config.OCR_MIN_CONFIDENCE can count as typos,
#         so OCR misreads are not held against the student. No rescaling of the other criteria.
#   D21 — a low-quality OCR file (config.OCR_LOW_QUALITY_MAX_UNCERTAIN_SHARE): Spelling is
#         not_evaluated, reason "ocr_low_quality" -> no overall score, analysis DONE + partial (D18).
REASON_OCR_LOW_QUALITY = "ocr_low_quality"

_DATA = Path(__file__).parent / "data"
# R1 (Merna, 2026-12-23): a public code profile on GitHub, GitLab or Bitbucket counts.
# The criterion keeps its contract name `github_link`.
_CODE_PROFILE = re.compile(
    r"(?:https?://)?(?:www\.)?(github\.com|gitlab\.com|bitbucket\.org)/([A-Za-z0-9](?:[A-Za-z0-9_.-]{0,38}))(?:/[\w.-]+)?",
    re.I)
_CODE_HOST_RESERVED = {
    "github.com": {"features", "about", "pricing", "login", "join", "topics", "explore", "settings", "orgs",
                   "marketplace", "enterprise", "sponsors"},
    "gitlab.com": {"explore", "users", "help", "dashboard", "-", "projects", "groups", "search", "admin"},
    "bitbucket.org": {"product", "account", "dashboard", "site", "repo", "workspace"},
}
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")
_URLISH = re.compile(r"\S+@\S+|(?:https?://|www\.)\S+|\b[\w.-]+\.(?:com|io|dev|net|org|co|ai)(?![A-Za-z])(?:/\S*)?"
                     r"|\S*-\S*\d\S*", re.I)   # last part: wrapped URL tails like "name-52214820a"
_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_DATES = re.compile(
    rf"\b{_MONTHS}\s*\d{{4}}\b|\b\d{{1,2}}/\d{{4}}\b|\b\d{{4}}/\d{{1,2}}\b|\b(?:19|20)\d{{2}}\b", re.I)
# A number is a measurement when it is not inside a word like "ES6", "S3", "B2" or "F1".
_NUMBER = re.compile(r"(?<![A-Za-z])\d[\d,.]*\s*(?:%|\+|x\b|k\b|m\b|st\b|nd\b|rd\b|th\b)?(?![A-Za-z])", re.I)
# An ordinal is a result only next to a ranking word: "3rd place", "ranked 5th". In "the 10th Annual
# Conference" it is just a name.
_ORDINAL = re.compile(r"\b\d+(?:st|nd|rd|th)\b", re.I)
_RANK_AFTER = re.compile(r"\s*(?:place|position|rank|prize|out\s+of)\b", re.I)
_RANK_BEFORE = re.compile(r"\b(?:ranked|placed|finished|won|came|winning)\s*$", re.I)
_WORD = re.compile(r"[A-Za-z]+(?:'[a-z]+)?")
_PREFIXES = {"multi", "non", "pre", "self", "cross", "inter", "semi", "anti", "sub", "post", "mid"}
_TOKEN = re.compile(r"[A-Za-z]+(?:[-'][A-Za-z]+)*")
# A word with an accented letter ("Française", "d'Égypte") is not English: drop it whole, so its
# ASCII pieces ("aise", "gypte") are not read as typos (eval week 4, E4).
_NON_ENGLISH_WORD = re.compile(r"[\w'’]*[\u00C0-\u024F][\w'’]*")
HEADER_PROSE_MIN_WORDS = 8          # a header line this long is prose (a summary), not a name or contacts
_BULLET_START = re.compile(r"^\s*(?:[-•*▪➢►●◦‣–]\s*)+")


class CVScoreError(Exception):
    code = "CV_SCORE_UNAVAILABLE"

    def __init__(self, criterion: str, reason: str):
        self.criterion = criterion
        self.reason = reason
        super().__init__(f"{self.code}: {criterion} — {reason}")

    def to_dict(self) -> dict:
        # `reason` is also at the top level so the UI can pick the right next step, e.g.
        # ocr_low_quality -> "upload a clearer copy" (Merna, 2026-12-22). `message` is a fallback (D11).
        message = _ERROR_MESSAGES.get(self.reason, "We couldn't calculate your CV Score for this file.")
        return {"code": self.code, "reason": self.reason, "message": message,
                "details": {"criterion": self.criterion, "reason": self.reason}}


_ERROR_MESSAGES = {
    # Approved by Merna (N9, 2026-12-22). Arabic: docs/cv_analyzer/output_schema.md.
    REASON_OCR_LOW_QUALITY: "We couldn't read this file clearly enough to score it. "
                            "Please upload a clearer copy of your CV — a text-based PDF works best.",
}


@dataclass
class CriterionResult:
    criterion: str
    points: int | None                 # None when not evaluated
    max: int
    details: dict = field(default_factory=dict)
    status: str = "evaluated"          # "evaluated" | "not_evaluated"
    reason: str | None = None          # reason code when not evaluated, e.g. "text_from_ocr"


@dataclass
class CVScore:
    value: int | None                  # None unless every criterion was evaluated (no partial score)
    breakdown: list[CriterionResult]
    feedback: list[dict]
    max: int = 100
    scoring_version: str = SCORING_VERSION

    @property
    def evaluation(self) -> str:
        return "complete" if self.value is not None else "partial"

    @property
    def display_text(self) -> str | None:
        return f"CV Score: {self.value}/100" if self.value is not None else None

    def error(self) -> CVScoreError | None:
        missing = next((c for c in self.breakdown if c.status == "not_evaluated"), None)
        return CVScoreError(missing.criterion, missing.reason) if missing else None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["evaluation"] = self.evaluation
        data["display_text"] = self.display_text
        return data


def score_cv(text: str, links: list[str] | None = None, extraction_method: str = "text",
             sections: list[Section] | None = None, ocr_uncertain_words: Iterable[str] = (),
             ocr_low_quality: bool = False) -> CVScore:
    """`ocr_uncertain_words` / `ocr_low_quality` come from the extraction when OCR was used."""
    sections = sections if sections is not None else split_sections(text)
    by_name = {s.name: s for s in sections}
    criteria = [
        ("github_link", lambda: _github(text, links or [])),
        ("quantified_achievements", lambda: _quantified(by_name)),
        ("spelling", lambda: _spelling(sections, extraction_method, ocr_uncertain_words, ocr_low_quality)),
        ("section_completeness", lambda: _completeness(text, by_name)),
    ]
    breakdown = []
    for name, compute in criteria:
        try:
            breakdown.append(compute())
        except CVScoreError as exc:
            breakdown.append(CriterionResult(name, None, WEIGHTS[name], status="not_evaluated", reason=exc.reason))
    complete = all(c.status == "evaluated" for c in breakdown)
    value = sum(c.points for c in breakdown) if complete else None
    return CVScore(value=value, breakdown=breakdown, feedback=_feedback(breakdown))


# ------------------------------------------------------------------ 1. GitHub / GitLab / Bitbucket link (20)

def _github(text: str, links: list[str]) -> CriterionResult:
    for candidate in [*links, text]:
        for m in _CODE_PROFILE.finditer(candidate):
            if m.group(2).lower() not in _CODE_HOST_RESERVED[m.group(1).lower()]:
                url = m.group(0)
                return CriterionResult("github_link", WEIGHTS["github_link"], WEIGHTS["github_link"], {"url": url})
    return CriterionResult("github_link", 0, WEIGHTS["github_link"], {"url": None})


# ------------------------------------------------------------------ 2. Quantified achievements (30)

def is_quantified(line: str) -> bool:
    """True when the line states a measurable result: a number that is not a date, a year or
    part of a name like "ES6"/"S3"."""
    cleaned = _DATES.sub(" ", _URLISH.sub(" ", line))
    cleaned = re.sub(r"\b(?:gpa|grade)\b.*", " ", cleaned, flags=re.I)        # GPA is not an achievement
    cleaned = _ORDINAL.sub(lambda m: m.group(0) if _is_rank(m) else " ", cleaned)
    return bool(_NUMBER.search(cleaned))


def _is_rank(m: re.Match) -> bool:
    return bool(_RANK_AFTER.match(m.string, m.end()) or _RANK_BEFORE.search(m.string[:m.start()]))


def _quantified(by_name: dict[str, Section]) -> CriterionResult:
    lines = [line for name in QUANTIFIED_SECTIONS if name in by_name
             for line in by_name[name].lines if is_quantified(line)]
    count = len(dict.fromkeys(lines))
    points = QUANTIFIED_POINTS.get(count, WEIGHTS["quantified_achievements"])
    return CriterionResult("quantified_achievements", points, WEIGHTS["quantified_achievements"],
                           {"quantified_lines": count, "examples": lines[:3]})


# ------------------------------------------------------------------ 3. Spelling (20)

@lru_cache(maxsize=1)
def _speller():
    try:
        from spellchecker import SpellChecker
    except ImportError:
        return None
    speller = SpellChecker()
    vocab = {w.strip().lower() for w in (_DATA / "tech_vocabulary.txt").read_text(encoding="utf-8").splitlines()
             if w.strip() and not w.startswith("#")}
    for term in Taxonomy.load().terms:
        vocab.update(_WORD.findall(term))
    speller.word_frequency.load_words(sorted(vocab))
    return speller


def misspelled_words(sections: list[Section], skip: Iterable[str] = ()) -> list[str]:
    """Distinct misspelled words. Only all-lowercase words of 3+ letters are checked: capitalised
    words are mostly names (people, companies, universities, tools) that no dictionary knows.
    "co-ordinated" / "multi-skilled" count as correct when the joined word or every part is known.
    Two neighbouring fragments that form a known word ("nati onal") are an extraction artefact,
    not the student's mistake, and are skipped. A lowercase word that the same CV also writes
    capitalised ("benha" next to "Benha University") is a name, not a typo. Words in `skip` (the
    OCR's uncertain words, D20) are never counted."""
    speller = _speller()
    if speller is None:
        raise CVScoreError("spelling", "spell_checker_not_installed")

    def known(word: str) -> bool:
        return not speller.unknown([word])

    skip = {w.lower() for w in skip}
    names = {t.lower() for s in sections for line in s.lines
             for t in _TOKEN.findall(_URLISH.sub(" ", line)) if not t.islower()}

    # How often each capitalised word appears anywhere but as the first word of a bullet: a word
    # that the CV also writes elsewhere ("Figma" in Skills) is a name, not a misspelled verb.
    names_elsewhere: Counter[str] = Counter()
    for section in sections:
        for line in section.lines:
            tokens = _TOKEN.findall(_NON_ENGLISH_WORD.sub(" ", _URLISH.sub(" ", line)))
            first = 1 if _BULLET_START.match(line) else 0
            names_elsewhere.update(t for t in tokens[first:] if not t.islower())

    typos: list[str] = []
    for section in sections:
        if section.heading:                           # "EDUCTION" was read as Education: its typo counts
            fuzzy = fuzzy_heading(section.heading)
            if fuzzy:
                typos.extend(fuzzy[1])
        if section.name == "contact":
            continue
        lines = section.lines
        if section.name == HEADER:                    # a summary with no heading sits in the header:
            lines = [l for l in lines if len(_URLISH.sub(" ", l).split()) >= HEADER_PROSE_MIN_WORDS
                     and not re.search(r"[\d|@]", l)]           # contact lines have numbers, "|" or "@"
        previous = ""
        carry = ""                                    # "manage-" at the end of a line + "ment" on the next
        for line in lines:
            clean = _NON_ENGLISH_WORD.sub(" ", _URLISH.sub(" ", line))
            if _URLISH.search(previous) and previous.rstrip().endswith("/"):
                clean = re.sub(r"^\s*\S+", " ", clean)     # rest of a link broken over two lines (E4)
            if carry:
                m = re.match(r"\s*([a-z]+)", clean)
                if m:
                    joined = carry + m.group(1)
                    compound = known(carry) and known(m.group(1))    # "decision-" + "making"
                    if not (known(joined) or compound) and joined not in skip and joined not in names:
                        typos.append(joined)
                    clean = clean[m.end():]
                carry = ""
            m = re.search(r"([A-Za-z]+)-\s*$", clean)
            if m:
                carry = m.group(1).lower()
                clean = clean[:m.start()]
            previous = line
            tokens = _TOKEN.findall(clean)
            starts_bullet = bool(_BULLET_START.match(line))
            for i, token in enumerate(tokens):
                if (i == 0 and starts_bullet and len(token) >= 4 and token[0].isupper() and token[1:].islower()
                        and token.lower() not in skip and not known(token.lower())
                        and names_elsewhere[token] == 0
                        and not (i + 1 < len(tokens) and tokens[i + 1][:1].isupper())   # "Benha University" (M11)
                        and speller.correction(token.lower()) not in (None, token.lower())):
                    typos.append(token.lower())       # "- Compleated training…": the first word of a bullet
                    continue                          # is a verb more than a name (eval week 4, E4)
                if not token.islower():
                    continue
                parts = [p for p in token.split("-") if p]
                if token in skip or any(p in skip for p in parts):
                    continue
                if "-" in token:
                    if known(token.replace("-", "")) or all(
                            known(p) or len(p) < 3 or p in _PREFIXES for p in parts):
                        continue
                    typos.append(token)
                    continue
                if len(token) < 3 or known(token) or token in names:
                    continue
                before = tokens[i - 1] if i > 0 else ""
                after = tokens[i + 1] if i + 1 < len(tokens) else ""
                if (before and known((before + token).lower())) or (after and known((token + after).lower())):
                    continue
                typos.append(token)
    return list(dict.fromkeys(typos))


def _spelling(sections: list[Section], extraction_method: str, uncertain: Iterable[str] = (),
              low_quality: bool = False) -> CriterionResult:
    ocr = extraction_method in ("ocr", "mixed")
    if ocr and low_quality:
        raise CVScoreError("spelling", REASON_OCR_LOW_QUALITY)
    typos = misspelled_words(sections, skip=uncertain if ocr else ())
    points = SPELLING_POINTS.get(len(typos), 0)
    return CriterionResult("spelling", points, WEIGHTS["spelling"], {"misspelled": typos[:10]})


# ------------------------------------------------------------------ 4. Section completeness (30)

def _completeness(text: str, by_name: dict[str, Section]) -> CriterionResult:
    def has(name: str) -> bool:
        return name in by_name and bool(by_name[name].lines)

    present = {
        "contact": bool(_EMAIL.search(text) or _PHONE.search(text)),
        "summary": has("summary"),
        "education": has("education"),
        "skills": has("skills"),
        "experience_or_projects": has("experience") or has("projects"),
    }
    per_item = WEIGHTS["section_completeness"] // len(SECTION_ITEMS)
    points = per_item * sum(present.values())
    return CriterionResult("section_completeness", points, WEIGHTS["section_completeness"],
                           {"present": [k for k, v in present.items() if v],
                            "missing": [k for k, v in present.items() if not v]})


# ------------------------------------------------------------------ feedback (fixed text)

_FEEDBACK = {
    "github_link": "Add a link to your GitHub, GitLab or Bitbucket profile so reviewers can see your code.",   # N10, Merna 2026-12-24
    "quantified_achievements": "Add numbers to your achievements — how many users, how much faster, "
                               "what percentage, how many features.",
    "spelling": "Check these words — they may be misspelled: {words}",   # N3, Merna 2026-12-23
    "section_completeness": "Add the missing CV sections: {missing}.",
}
_SECTION_LABELS = {"contact": "contact details", "summary": "Summary", "education": "Education",
                   "skills": "Skills", "experience_or_projects": "Experience or Projects"}


# The UI shows approved text by `code` + `params` (D-20: Arabic only from the approved catalogue);
# `message` is an English fallback only. Any wording change goes through Merna.
_FEEDBACK_CODES = {
    "github_link": "GITHUB_LINK_MISSING",
    "quantified_achievements": "FEW_QUANTIFIED_ACHIEVEMENTS",
    "spelling": "POSSIBLE_MISSPELLINGS",
    "section_completeness": "SECTIONS_MISSING",
}


def _feedback(breakdown: list[CriterionResult]) -> list[dict]:
    items = []
    for c in breakdown:
        if c.status != "evaluated" or c.points == c.max:
            continue
        params: dict = {}
        message = _FEEDBACK[c.criterion]
        if c.criterion == "spelling":
            params = {"words": c.details["misspelled"][:5]}
            message = message.format(words=", ".join(params["words"]))
        elif c.criterion == "section_completeness":
            params = {"sections": c.details["missing"]}
            message = message.format(missing=", ".join(_SECTION_LABELS[m] for m in c.details["missing"]))
        elif c.criterion == "quantified_achievements":
            params = {"found": c.details["quantified_lines"], "for_full_points": max(QUANTIFIED_POINTS) + 1}
        items.append({"criterion": c.criterion, "code": _FEEDBACK_CODES[c.criterion], "params": params,
                      "message": message})
    return items
