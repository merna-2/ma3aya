"""Skill vocabulary used by the ResponseValidator, built from M2's Skills Taxonomy v1.

Source: the taxonomy CSVs skills.csv and skill_aliases.csv, the same files
load_taxonomy.py loads into PostgreSQL. Only these two are read here: the validator
needs skill names and spellings, not tracks, levels or assessment questions.

Where the files are looked for:
  * the folder in the environment variable MA3AYA_TAXONOMY_DIR, if it is set;
  * otherwise <project>/cv_analyzer/data/taxonomy/, the copy the CV analyzer uses, so
    the project has one copy of the current aliases to update.
Missing or broken files raise at import time, so a bad export is noticed at startup,
not at the first student question.

How a taxonomy row becomes vocabulary entries
---------------------------------------------
Every spelling of a skill is collected: the display name ("Docker & Containers"), the
parts of that name ("Docker", "Containers"), the skill_code ("docker") and every alias
("docker compose", "dockerfile"...). They all map to ONE key, the canonical name, so
student data stored as a code, a name or an alias is recognised as the same skill.

Spellings that are also ordinary English words ("rest", "express", "containers",
"caching", "bootstrap", "flutter"...) are listed in AMBIGUOUS. They go into a second
entry for the same skill, flagged ambiguous: matched only in their exact capitalised
form and never as the first word of a sentence, so "the rest of the plan" or "a
bootstrap fund" is not read as a skill (see core/validator.py). Both entries carry the
same canonical name, so the validator treats them as one skill.
Trade-off: a skill written in lowercase or at the start
of a sentence through an ambiguous spelling only ("you already know rest") is not caught.

Taxonomy gaps
-------------
Skills that taxonomy v1 does not have yet (Java, C++, C#, PHP, Go, Rust, GraphQL...)
are kept in EXTRA_SKILLS, so the validator still catches "you already know Java" when
the stored data does not list it. An extra is dropped automatically as soon as the
taxonomy gains one of its spellings. Report missing skills to M2 instead of growing it.

Aliases follow the taxonomy's grouping: "Flask" and "Django" are aliases of fastapi,
"Next.js" of react, "Swift" of mobile_fundamentals. So a student whose stored skills
include FastAPI may be told "your Django experience". Change that in the taxonomy, not here.
"""
import csv
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Skill:
    name: str
    aliases: tuple = ()
    ambiguous: bool = False


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TAXONOMY_DIR = PROJECT_ROOT / "cv_analyzer" / "data" / "taxonomy"
TAXONOMY_DIR_ENV = "MA3AYA_TAXONOMY_DIR"
SKILLS_FILE = "skills.csv"
ALIASES_FILE = "skill_aliases.csv"

# Spellings that are also ordinary words (casefold -> the only spelling that counts).
AMBIGUOUS = {
    # tools and frameworks named like English words
    "react": "React", "rest": "REST", "node": "Node", "express": "Express",
    "swift": "Swift", "dart": "Dart", "flutter": "Flutter", "flask": "Flask",
    "pandas": "Pandas", "provider": "Provider", "hive": "Hive", "expo": "Expo",
    "bloc": "BLoC", "helm": "Helm", "hibernate": "Hibernate", "sass": "Sass",
    "tailwind": "Tailwind", "bootstrap": "Bootstrap", "jest": "Jest",
    "cypress": "Cypress", "playwright": "Playwright", "selenium": "Selenium",
    "lighthouse": "Lighthouse", "looker": "Looker", "prometheus": "Prometheus",
    "azure": "Azure", "transformers": "Transformers", "ajax": "AJAX",
    "core data": "Core Data",
    # general words used as skill names or aliases
    "statistics": "Statistics", "probability": "Probability", "stats": "Stats",
    "caching": "Caching", "cache": "Cache", "containers": "Containers",
    "automation": "Automation", "scripting": "Scripting", "monitoring": "Monitoring",
    "logging": "Logging", "networking": "Networking", "navigation": "Navigation",
    "notifications": "Notifications", "authentication": "Authentication",
    "authorization": "Authorization", "visualization": "Visualization",
    "charts": "Charts", "classification": "Classification", "regression": "Regression",
    "clustering": "Clustering", "preprocessing": "Preprocessing",
    "algorithms": "Algorithms", "problem solving": "Problem Solving",
    "terminal": "Terminal", "mocking": "Mocking", "normalization": "Normalization",
    "scalability": "Scalability", "dashboards": "Dashboards",
    # short acronyms that are also words or other names
    "ml": "ML", "dl": "DL", "ts": "TS", "hig": "HIG", "cnn": "CNN", "elk": "ELK",
    "iam": "IAM", "llm": "LLM",
}

# A canonical name must not be an ambiguous word: it is the validator's key and the
# name shown in its error messages. Skills whose display name is one get another here.
CANONICAL_OVERRIDES = {"react": "React.js"}

# Not in taxonomy v1 yet (see the module docstring). Each is skipped automatically once
# the taxonomy contains any of its spellings.
EXTRA_SKILLS = [
    Skill("Java"), Skill("C++"), Skill("C#"), Skill("PHP"),
    Skill("Go", ambiguous=True), Skill("R", ambiguous=True),
    Skill("C", ambiguous=True), Skill("Rust", ambiguous=True),
    Skill("Kafka"), Skill("RabbitMQ"), Skill("Spark", ("PySpark",), ambiguous=True),
    Skill("Hadoop"), Skill("Airflow"), Skill("Elasticsearch"),
    # No bare "Spring" alias: "apply this spring" is a season, not a framework.
    Skill("Spring Boot", ("Spring Framework",)), Skill("Laravel"), Skill("ASP.NET"),
    Skill("Angular"), Skill("Vue", ("Vue.js",), ambiguous=True), Skill("GraphQL"),
    Skill("Nginx"), Skill("OpenCV"), Skill("Jupyter"), Skill("Figma"),
    Skill("Cybersecurity"), Skill("Excel", ambiguous=True),
]


def taxonomy_dir():
    """Folder holding the taxonomy CSVs (environment variable first, then the default)."""
    return Path(os.environ.get(TAXONOMY_DIR_ENV) or DEFAULT_TAXONOMY_DIR)


def _read_csv(path):
    if not path.is_file():
        raise FileNotFoundError(
            f"taxonomy file not found: {path}. Copy {SKILLS_FILE} and {ALIASES_FILE} "
            f"from M2's taxonomy into {DEFAULT_TAXONOMY_DIR}, or set {TAXONOMY_DIR_ENV}."
        )
    with open(path, newline="", encoding="utf-8-sig") as f:  # -sig: Excel adds a BOM
        return list(csv.DictReader(f))


def _name_parts(display):
    """"Docker & Containers" -> ["Docker", "Containers"];
    "ORM (SQLAlchemy / Prisma)" -> ["ORM", "SQLAlchemy", "Prisma"].
    "CI/CD Pipelines" stays whole: a slash splits only with spaces around it, or
    inside the parentheses."""
    head, _, inner = display.partition("(")
    parts = re.split(r"\s+[&/]\s+", head.strip())
    if inner:
        parts += re.split(r"\s*[/,]\s*", inner.rstrip(") "))
    return [p.strip() for p in parts if p.strip()]


def load_taxonomy_vocabulary(folder=None):
    """Build the vocabulary from the taxonomy CSVs in `folder` (default: taxonomy_dir())."""
    folder = Path(folder) if folder is not None else taxonomy_dir()
    skill_rows = _read_csv(folder / SKILLS_FILE)
    alias_rows = _read_csv(folder / ALIASES_FILE)

    aliases_of = {}
    codes = [str(r.get("skill_code", "")).strip() for r in skill_rows]
    if any(not c for c in codes):
        raise ValueError(f"{SKILLS_FILE}: a row has no skill_code")
    if len(set(codes)) != len(codes):
        raise ValueError(f"{SKILLS_FILE}: duplicate skill_code")
    for r in alias_rows:
        code = str(r.get("skill_code", "")).strip()
        alias = str(r.get("alias", "")).strip()
        if code not in codes:
            raise ValueError(f"{ALIASES_FILE}: alias '{alias}' -> unknown skill '{code}'")
        if alias:
            aliases_of.setdefault(code, []).append(alias)

    owner = {}  # casefold spelling -> skill_code (one spelling, one skill)

    def claim(spelling, code):
        k = spelling.casefold()
        if owner.setdefault(k, code) != code:
            raise ValueError(f"taxonomy: '{spelling}' names both {owner[k]} and {code}")

    vocabulary = []
    for row, code in zip(skill_rows, codes):
        display = str(row.get("name", "")).strip() or code
        canonical = CANONICAL_OVERRIDES.get(code, display)
        if canonical.casefold() in AMBIGUOUS:
            raise ValueError(
                f"canonical name '{canonical}' of {code} is an ordinary word: "
                "add the skill to CANONICAL_OVERRIDES"
            )
        spellings, seen = [], set()
        for s in (canonical, display, *_name_parts(display), code, *aliases_of.get(code, [])):
            if s.casefold() not in seen:
                seen.add(s.casefold())
                spellings.append(s)

        normal, ambiguous = [], []
        for s in spellings:
            claim(s, code)
            k = s.casefold()
            if k == canonical.casefold():
                continue
            if k in AMBIGUOUS:
                ambiguous.append(AMBIGUOUS[k])
            else:
                normal.append(s)
        vocabulary.append(Skill(canonical, tuple(normal)))
        if ambiguous:
            vocabulary.append(Skill(canonical, tuple(ambiguous), ambiguous=True))

    for extra in EXTRA_SKILLS:
        names = (extra.name, *extra.aliases)
        if any(n.casefold() in owner for n in names):
            continue  # the taxonomy covers it now
        for n in names:
            claim(n, f"extra:{extra.name}")
        vocabulary.append(extra)
    return vocabulary


def load_vocabulary(path):
    """Build the vocabulary from a JSON export (list of rows).

    Each row: {"name": "PostgreSQL", "aliases": ["Postgres"], "ambiguous": false}.
    Other keys (e.g. "canonical_id") are ignored. Raises ValueError on a bad row so a
    broken export is noticed at startup, not at the first student question.
    Kept for tests and tools; the app uses the taxonomy CSVs (load_taxonomy_vocabulary).
    """
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)
    skills, seen = [], set()
    for row in rows:
        name = str(row.get("name", "")).strip()
        if not name:
            raise ValueError(f"taxonomy row without a name: {row}")
        if name.casefold() in seen:
            raise ValueError(f"duplicate skill in taxonomy: {name}")
        seen.add(name.casefold())
        aliases = tuple(str(a).strip() for a in row.get("aliases", []) if str(a).strip())
        skills.append(Skill(name, aliases, bool(row.get("ambiguous", False))))
    return skills


SKILLS = load_taxonomy_vocabulary()