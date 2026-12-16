"""Strengths, skill gaps, next action and explanation (spec §2.6).

Ordering is PROVISIONAL (D-P5/D-P7): it differs from the Skill Gap priority
formula (master §4.2) until the readiness gaps are aligned with the Skill Gap
API. Message wording beyond the spec's examples is provisional copy.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from .config import MAX_GAPS, MAX_STRENGTHS, STRENGTH_MIN_COVERAGE
from .models import NextAction, SkillItem, Unit
from .rounding import tie_key

_TYPE_LABEL = {"must_have": "must-have", "should_have": "should-have", "nice_to_have": "nice-to-have"}


def _item(u: Unit, skill_names: Mapping[str, str]) -> SkillItem:
    return SkillItem(
        unit_key=u.key,
        skill_code=u.representative_skill,
        skill_name=skill_names[u.representative_skill],
        alternative_group=u.alternative_group,
        requirement_type=u.requirement_type,
        current_level=u.current_level,
        target_level=u.target_level,
        coverage=u.coverage,
    )


def strengths(units: Sequence[Unit], skill_names: Mapping[str, str]) -> list[SkillItem]:
    """coverage >= 0.5, by w·coverage desc, ties by unit key asc, max 5."""
    picked = [u for u in units if u.coverage >= STRENGTH_MIN_COVERAGE]
    picked.sort(key=lambda u: (-tie_key(u.weight * u.coverage), u.key))
    return [_item(u, skill_names) for u in picked[:MAX_STRENGTHS]]


def skill_gaps(units: Sequence[Unit], skill_names: Mapping[str, str]) -> list[SkillItem]:
    """coverage < 1, by w·(1−coverage) desc, ties by unit key asc, max 5."""
    picked = [u for u in units if u.coverage < 1.0]
    picked.sort(key=lambda u: (-tie_key(u.weight * (1.0 - u.coverage)), u.key))
    return [_item(u, skill_names) for u in picked[:MAX_GAPS]]


def next_action(gaps: Sequence[SkillItem], track_name: str) -> NextAction:
    if not gaps:
        return NextAction(
            type="maintain",
            message=(f"You meet the target level for every {track_name} requirement. Keep practising to stay current."),
        )
    g = gaps[0]
    if g.current_level == 0:
        msg = (
            f"Start with {g.skill_name} — it is a {_TYPE_LABEL[g.requirement_type]} "
            f"{track_name} skill you haven't covered yet."
        )
    else:
        msg = f"Strengthen {g.skill_name} — take it from level {g.current_level} to level {g.target_level}."
    return NextAction(type="improve_skill", message=msg, skill=g)


def explanation(track_name: str, strong: Sequence[SkillItem], gaps: Sequence[SkillItem]) -> str:
    base = (
        f"Your score combines how many {track_name} skills you have at the required level, "
        "your CV quality and your assessment."
    )
    if strong and gaps:
        return f"{base} Your strongest area is {strong[0].skill_name}; your biggest gap is {gaps[0].skill_name}."
    if gaps:
        return f"{base} Your biggest gap is {gaps[0].skill_name}."
    if strong:
        return f"{base} Your strongest area is {strong[0].skill_name}, and you meet every target level."
    return base
