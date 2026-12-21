"""Loads Aya's Skills Taxonomy (skills.csv + skill_aliases.csv) into a term -> skill_code index.

The bundled copy in cv_analyzer/data/taxonomy/ comes from the backend repo
(migrations/data/0005_aya_taxonomy). Aya owns these files; never edit them here —
ask her to change the source and copy the new version in (see data/taxonomy/SOURCE.md).
"""

from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_TAXONOMY_DIR = Path(__file__).parent / "data" / "taxonomy"


@dataclass(frozen=True)
class Skill:
    code: str
    name: str
    category: str


@dataclass
class Taxonomy:
    skills: dict[str, Skill]
    terms: dict[str, str]                       # normalized term -> skill_code
    conflicts: list[str] = field(default_factory=list)
    list_only: frozenset[str] | None = None     # from a `list_only` column, if Aya adds one
    ignore_phrases: tuple[str, ...] = ()        # Aya's skill_ignore_phrases.csv: text that is never a skill

    @classmethod
    def load(cls, directory: str | Path = DEFAULT_TAXONOMY_DIR) -> "Taxonomy":
        directory = Path(directory)
        with open(directory / "skills.csv", encoding="utf-8-sig", newline="") as f:
            skills = {
                row["skill_code"].strip(): Skill(row["skill_code"].strip(), row["name"].strip(), row["category"].strip())
                for row in csv.DictReader(f)
            }
        with open(directory / "skill_aliases.csv", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        aliases = [(row["skill_code"].strip(), row["alias"]) for row in rows]
        list_only = None
        if rows and "list_only" in rows[0]:
            list_only = frozenset(normalize_term(r["alias"]) for r in rows
                                  if str(r.get("list_only", "")).strip().lower() in ("1", "true", "yes"))

        terms: dict[str, str] = {}
        conflicts: list[str] = []

        def add(term: str, code: str) -> None:
            key = normalize_term(term)
            if not key:
                return
            if key in terms and terms[key] != code:
                conflicts.append(f"'{key}': {terms[key]} vs {code}")
                return
            terms[key] = code

        for code, alias in aliases:
            if code not in skills:
                conflicts.append(f"alias '{alias}' points to unknown skill '{code}'")
                continue
            add(alias, code)
        # Mechanical variants of the official name, so "Unit Testing" or "Kubernetes" match even
        # though Aya's alias list does not repeat the name itself.
        for code, skill in skills.items():
            add(skill.name, code)
            add(re.sub(r"\s*\(.*?\)\s*", " ", skill.name), code)   # "ORM (SQLAlchemy / Prisma)" -> "ORM"
            add(code.replace("_", " "), code)
        ignore: tuple[str, ...] = ()
        ignore_file = directory / "skill_ignore_phrases.csv"
        if ignore_file.exists():
            with open(ignore_file, encoding="utf-8-sig", newline="") as f:
                ignore = tuple(dict.fromkeys(
                    key for key in (normalize_term(r["phrase"]) for r in csv.DictReader(f)) if key))
        return cls(skills=skills, terms=terms, conflicts=conflicts, list_only=list_only, ignore_phrases=ignore)


def normalize_term(term: str) -> str:
    term = unicodedata.normalize("NFKC", term).lower().strip()
    term = re.sub(r"\s+", " ", term)
    return term.strip(" .,;:-")
