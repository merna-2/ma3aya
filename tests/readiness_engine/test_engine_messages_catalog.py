"""docs/readiness/messages_catalog.json stays in step with what the engine sends (D-C16).

`en` must be exactly the API's English text; `ar` must carry the same placeholders, no
probability wording, and the neutral form (no gendered imperatives, Merna 2026-12-21).
"""

from __future__ import annotations

import json
import re
from typing import Any

import pytest
from engine_helpers import ROOT, load_fixtures, make_input

from app.readiness_engine import EmployabilityEngine, ReadinessError, Track
from app.readiness_engine.bias import BIAS_STATEMENT_TEXT, BIAS_STATEMENT_VERSION
from app.readiness_engine.response import INTERNAL, success_body

CATALOG: dict[str, Any] = json.loads((ROOT / "docs" / "readiness" / "messages_catalog.json").read_text(encoding="utf-8"))
FIX = load_fixtures()
CASES = {c["id"]: c for c in FIX["cases"]}
B = CASES["B_backend_medium"]
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
# Masculine imperatives / present-tense forms the neutral copy must not use.
GENDERED = {"أكمل", "ارفع", "اختر", "ابدأ", "حاول", "واصل", "استخدم", "طور", "قو", "تمتلكها", "تعمل", "أنت", "لتعرف"}
DIACRITICS = re.compile("[\u064B-\u0652]")


def _entries() -> list[tuple[str, dict[str, str]]]:
    out = []
    for group, items in CATALOG.items():
        if group.startswith("_"):
            continue
        for key, entry in items.items():
            if not key.startswith("_"):
                out.append((f"{group}.{key}", entry))
    return out


@pytest.mark.parametrize("name, entry", _entries(), ids=[n for n, _ in _entries()])
def test_arabic_matches_english_placeholders_and_is_neutral(name: str, entry: dict[str, str]) -> None:
    assert set(PLACEHOLDER.findall(entry["ar"])) == set(PLACEHOLDER.findall(entry["en"])), name
    assert not re.search(r"%|نسبة|فرصة|احتمال(?!ًا للحصول)", entry["ar"]), name
    words = {DIACRITICS.sub("", w) for w in re.findall(r"[\u0600-\u06FF]+", entry["ar"])}
    assert not words & GENDERED, (name, words & GENDERED)


def test_bias_statement_is_the_engine_text() -> None:
    assert CATALOG["bias_statement"][BIAS_STATEMENT_VERSION]["en"] == BIAS_STATEMENT_TEXT


def _error(engine: EmployabilityEngine, **over: Any) -> ReadinessError:
    with pytest.raises(ReadinessError) as exc:
        engine.compute(make_input(B, **over))
    return exc.value


def test_error_messages_are_the_engine_text(engine: EmployabilityEngine) -> None:
    inp = make_input(B)
    assert inp.track is not None
    produced = [
        _error(engine, track_id=None, track=None),
        _error(engine, track_id="quantum", track=None),
        _error(engine, track=Track(inp.track.career_code, inp.track.name, False, inp.track.requirements)),
        _error(engine, assessment=None),
        _error(engine, cv_score=None),
        _error(engine, student_skills=()),
    ]
    for err in produced:
        assert CATALOG["error"][err.code]["en"] == err.message, err.code
    assert CATALOG["error"]["INTERNAL_ERROR"]["en"] == INTERNAL.body["error"]["message"]


def test_legacy_message_is_the_backend_text() -> None:
    source = (ROOT / "app" / "readiness.py").read_text(encoding="utf-8")
    assert f'"{CATALOG["error"]["NO_ASSESSMENT_LEGACY"]["en"]}"' in source


def _render(lang: str, data: dict[str, Any]) -> tuple[str, str]:
    """Build next_action and explanation the way the frontend will, from response fields only."""
    na, expl = data["next_action"], CATALOG["explanation"]
    track = data["track_name"]
    if na["type"] == "maintain":
        action = CATALOG["next_action"]["maintain"][lang].format(track_name=track)
    elif na["current_level"] == 0:
        label = CATALOG["type_label"][data["skill_gaps"][0]["requirement_type"]][lang]
        action = CATALOG["next_action"]["improve_skill_new"][lang].format(
            skill_name=na["skill_name"], type_label=label, track_name=track)
    else:
        action = CATALOG["next_action"]["improve_skill_level_up"][lang].format(
            skill_name=na["skill_name"], current_level=na["current_level"], target_level=na["target_level"])
    strong, gaps = data["strengths"], data["skill_gaps"]
    text = expl["base"][lang].format(track_name=track)
    if strong and gaps:
        text += " " + expl["strength_and_gap"][lang].format(strength=strong[0]["skill_name"], gap=gaps[0]["skill_name"])
    elif gaps:
        text += " " + expl["gap_only"][lang].format(gap=gaps[0]["skill_name"])
    elif strong:
        text += " " + expl["strength_only"][lang].format(strength=strong[0]["skill_name"])
    return action, text


def _bodies(engine: EmployabilityEngine) -> list[dict[str, Any]]:
    bodies = [success_body(engine.compute(make_input(case)))["data"] for case in FIX["cases"]]
    inp = make_input(B)
    assert inp.track is not None
    full = {r.skill_code: r.target_level for r in inp.track.requirements}
    bodies.append(success_body(engine.compute(make_input({**B, "skills": full})))["data"])  # maintain
    return bodies


def test_catalog_rebuilds_the_engine_english_from_response_fields(engine: EmployabilityEngine) -> None:
    bodies = _bodies(engine)
    assert {b["next_action"]["type"] for b in bodies} == {"improve_skill", "maintain"}
    for data in bodies:
        action, explanation = _render("en", data)
        assert action == data["next_action"]["message"]
        assert explanation == data["explanation"]
        _render("ar", data)  # every Arabic template formats with the same fields
