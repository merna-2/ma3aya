"""Server-attached readiness texts in the reply language (book chapter, section 6).

The fairness statement and the next step that the server adds to a Mentor reply come
from the readiness engine's approved bilingual catalog
(docs/readiness/messages_catalog.json), never from text written here:

  * fairness statement: bias_statement[<version>][<lang>], where <version> is
    data.bias_fairness_statement.version of the readiness response (e.g. "bfs-0.3");
  * next step, by data.next_action.type:
        maintain                              -> next_action.maintain
        improve_skill, current_level == 0     -> next_action.improve_skill_new
        improve_skill, current_level >= 1     -> next_action.improve_skill_level_up
    Placeholders are filled from the response fields named in the entry's "from";
    "type_label[...]" is looked up in the catalog's type_label group.

Only "Employability Score: X/100" stays in English in both languages (core.messages).

The catalog path can be overridden with MA3AYA_READINESS_CATALOG.
"""
import json
import logging
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger(__name__)

DEFAULT_CATALOG = Path(__file__).resolve().parents[1] / "docs" / "readiness" / "messages_catalog.json"
LANGUAGES = ("en", "ar")
_PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
_TYPE_LABEL = re.compile(r"type_label\[(.+)\]")
_STEP = re.compile(r"([A-Za-z_]+)(?:\[(\d+)\])?")


def catalog_path() -> Path:
    return Path(os.getenv("MA3AYA_READINESS_CATALOG") or DEFAULT_CATALOG)


@lru_cache(maxsize=1)
def load_catalog() -> dict[str, Any]:
    """The approved catalog. A missing or broken file is a deployment bug: it raises."""
    catalog = json.loads(catalog_path().read_text(encoding="utf-8"))
    for group in ("bias_statement", "next_action", "type_label"):
        if group not in catalog:
            raise ValueError(f"readiness messages catalog has no '{group}' group")
    return catalog


def _path(expr: str, root: dict[str, Any]) -> Any:
    """'data.skill_gaps[0].requirement_type' read from {'data': ...}."""
    value: Any = root
    for part in expr.split("."):
        m = _STEP.fullmatch(part)
        if m is None:
            raise KeyError(expr)
        value = value[m.group(1)]
        if m.group(2) is not None:
            value = value[int(m.group(2))]
    return value


def _resolve(expr: str, root: dict[str, Any], lang: str, catalog: dict[str, Any]) -> Any:
    m = _TYPE_LABEL.fullmatch(expr)
    if m:
        return catalog["type_label"][_path(m.group(1), root)][lang]
    return _path(expr, root)


def _fill(entry: dict[str, Any], root: dict[str, Any], lang: str, catalog: dict[str, Any]) -> str:
    template = entry[lang]
    values = {name: _resolve(expr, root, lang, catalog) for name, expr in entry.get("from", {}).items()}
    missing = set(_PLACEHOLDER.findall(template)) - set(values)
    if missing:
        raise KeyError(f"no 'from' for placeholders {sorted(missing)}")
    return template.format(**values)


def next_action_key(next_action: dict[str, Any]) -> Optional[str]:
    kind = next_action.get("type")
    if kind == "maintain":
        return "maintain"
    if kind == "improve_skill":
        return "improve_skill_new" if next_action.get("current_level") == 0 else "improve_skill_level_up"
    return None


def fairness_statement(data: dict[str, Any], lang: str) -> Optional[str]:
    """Approved statement for the response's version, or None (then no score is shown)."""
    try:
        version = data["bias_fairness_statement"]["version"]
        return load_catalog()["bias_statement"][version][lang]
    except (KeyError, TypeError):
        log.error("no approved fairness statement for this readiness response (lang=%s)", lang)
        return None


def next_step(data: dict[str, Any], lang: str) -> Optional[str]:
    """The readiness next action in the reply language, or None if it cannot be built."""
    catalog = load_catalog()
    try:
        key = next_action_key(data["next_action"])
        if key is None:
            raise KeyError(f"unknown next_action.type {data['next_action'].get('type')!r}")
        return _fill(catalog["next_action"][key], {"data": data}, lang, catalog)
    except (KeyError, IndexError, TypeError, ValueError) as e:
        log.error("readiness next step could not be built (lang=%s): %r", lang, e)
        return None
