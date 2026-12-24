"""SkillNormalizer: finds taxonomy terms in text and returns canonical skill codes.

Two matching modes:
- free text (sentences in Summary, Experience, ...): only unambiguous terms match.
- skill lists (the Skills section, "Project — tech, tech" stacks): every term matches,
  including ambiguous ones such as "rest", "provider" or "caching".
Ambiguous terms are common English words that are a skill only when listed as one.

Matching is case-insensitive, whole-term only ("js" never matches inside "json"), and the
longest term wins ("github actions" -> ci_cd, not git). Aya's ignore phrases ("helm charts",
"cloud provider", "rest of", ...) are blanked out first, in both modes, so no term inside them matches.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from cv_analyzer.taxonomy import Taxonomy, normalize_term

# FALLBACK ONLY. Since taxonomy v4 (2026-12-22, D24) skill_aliases.csv has Aya's `list_only` column,
# and the data is the authority (Taxonomy.list_only). This list is used only for a taxonomy file
# without that column (e.g. an older copy). Terms that only count inside a skill list.
AMBIGUOUS_TERMS = frozenset({
    "rest", "provider", "navigation", "app navigation", "notifications", "automation", "caching", "cache",
    "logging", "monitoring", "containers", "regression", "classification", "clustering", "charts",
    "visualization", "transformers", "problem solving", "authentication", "authorization", "networking",
    "terminal", "express", "node", "android", "hive", "scalability", "stats", "probability", "ml", "dl",
    "ts", "js", "py", "cnn", "rnn", "preprocessing", "normalization", "mocking", "data science",
    "mobile apps", "app development", "performance optimization", "data modeling", "local storage",
    "secure storage", "web basics", "material design", "mobile ui", "mobile ux", "viewmodel", "cron jobs",
    "data preparation", "feature selection", "feature extraction", "observability", "firewalls",
    "hig", "rag",                                    # added on Aya's review (2026-12-16)
})

_BOUNDARY_BEFORE = r"(?<![a-z0-9+#])"
_BOUNDARY_AFTER = r"(?![a-z0-9#]|\.[a-z0-9])"   # "node" must not match the start of "node.js"


@dataclass(frozen=True)
class TermMatch:
    skill_code: str
    term: str          # as written in the CV
    start: int
    end: int


class SkillNormalizer:
    def __init__(self, taxonomy: Taxonomy, ambiguous: frozenset[str] | None = None):
        self.taxonomy = taxonomy
        if ambiguous is None:
            ambiguous = taxonomy.list_only if taxonomy.list_only is not None else AMBIGUOUS_TERMS
        # "offline-first" == "offline first", "roc-auc" == "roc auc"
        self._by_canon = {_canon(t): code for t, code in taxonomy.terms.items()}
        all_terms = sorted(taxonomy.terms, key=len, reverse=True)
        strict_terms = [t for t in all_terms if t not in ambiguous]
        self._all = self._compile(all_terms)
        self._strict = self._compile(strict_terms)
        ignore = sorted(taxonomy.ignore_phrases, key=len, reverse=True)
        self._ignore = self._compile_ignore(ignore) if ignore else None

    @staticmethod
    def _compile_ignore(phrases: list[str]) -> re.Pattern:
        parts = [re.sub(r"(?:\\ |\\-|-| )+", r"[\\s-]+", re.escape(p)) for p in phrases]
        return re.compile(f"{_BOUNDARY_BEFORE}(?:{'|'.join(parts)}){_BOUNDARY_AFTER}")

    @staticmethod
    def _compile(terms: list[str]) -> re.Pattern:
        parts = []
        for term in terms:
            piece = re.sub(r"(?:\\ |\\-|-| )+", r"[\\s-]+", re.escape(term))
            if term[-1].isalpha() and len(term) >= 3 and not term.endswith("s"):
                piece += "s?"                          # "LLMs", "containers"
            elif " " in term and term.endswith("s") and not term.endswith("ss"):
                piece += "?"                           # "web apis" also matches "Web API"
            parts.append(piece)
        return re.compile(f"{_BOUNDARY_BEFORE}(?:{'|'.join(parts)}){_BOUNDARY_AFTER}")

    def find(self, text: str, list_context: bool = False) -> list[TermMatch]:
        pattern = self._all if list_context else self._strict
        lowered = text.lower()
        if self._ignore is not None:   # same length, so match positions still point into `text`
            lowered = self._ignore.sub(lambda m: " " * len(m.group()), lowered)
        matches = []
        for m in pattern.finditer(lowered):
            code = self.resolve(m.group())
            matches.append(TermMatch(code, text[m.start():m.end()], m.start(), m.end()))
        return matches

    def resolve(self, term: str) -> str | None:
        """Canonical skill_code for one exact term (e.g. a skill-list item), or None."""
        key = _canon(normalize_term(term))
        if key in self._by_canon:
            return self._by_canon[key]
        if key.endswith("s") and key[:-1] in self._by_canon:
            return self._by_canon[key[:-1]]
        return self._by_canon.get(key + "s")


def _canon(term: str) -> str:
    return re.sub(r"[\s-]+", " ", term).strip()
