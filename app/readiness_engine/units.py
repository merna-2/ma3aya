"""Effective skill levels and requirement units (spec §1.1, §2.1)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from .config import DEFAULT_DEMAND, REQUIREMENT_WEIGHTS
from .models import DemandTable, Requirement, StudentSkill, Unit


def effective_levels(
    skills: Sequence[StudentSkill], skill_names: Mapping[str, str]
) -> tuple[dict[str, int], list[str]]:
    """Highest level per skill across all sources/records.

    Skills absent from the taxonomy catalog are ignored and reported as
    warnings (spec §1.1). Skills not required by the track are simply never
    looked up, so they cannot affect the score.
    """
    levels: dict[str, int] = {}
    unknown: set[str] = set()
    for s in skills:
        if s.skill_code not in skill_names:
            unknown.add(s.skill_code)
            continue
        levels[s.skill_code] = max(levels.get(s.skill_code, 0), s.level)
    warnings = [f"unknown skill_code ignored: {code}" for code in sorted(unknown)]
    return levels, warnings


def coverage(level: int, target_level: int) -> float:
    """min(level / target_level, 1); target_level >= 1 is validated upstream."""
    return min(level / target_level, 1.0)


def _demand(req: Requirement, table: DemandTable | None) -> float:
    if table is None:
        return DEFAULT_DEMAND[req.requirement_type]
    return float(table.values[req.skill_code])


def build_units(
    requirements: Sequence[Requirement],
    levels: Mapping[str, int],
    demand: DemandTable | None,
) -> list[Unit]:
    """One unit per standalone requirement; one unit per alternative group.

    Group rules (spec §2.1): coverage = max member coverage; weight and demand
    = max over members; representative = member with the highest coverage,
    first in requirement (CSV) order on ties. Unit order = first appearance.
    """
    grouped: dict[str, list[Requirement]] = {}
    order: list[str] = []
    for r in requirements:
        key = r.alternative_group or r.skill_code
        if key not in grouped:
            grouped[key] = []
            order.append(key)
        grouped[key].append(r)

    units: list[Unit] = []
    for key in order:
        members = grouped[key]
        best = members[0]
        best_cov = coverage(levels.get(best.skill_code, 0), best.target_level)
        for m in members[1:]:
            c = coverage(levels.get(m.skill_code, 0), m.target_level)
            if c > best_cov:  # strict: first member wins ties
                best, best_cov = m, c
        heaviest = members[0]
        for m in members[1:]:
            if REQUIREMENT_WEIGHTS[m.requirement_type] > REQUIREMENT_WEIGHTS[heaviest.requirement_type]:
                heaviest = m
        units.append(
            Unit(
                key=key,
                alternative_group=members[0].alternative_group,
                requirement_type=heaviest.requirement_type,
                weight=REQUIREMENT_WEIGHTS[heaviest.requirement_type],
                demand=max(_demand(m, demand) for m in members),
                coverage=best_cov,
                representative_skill=best.skill_code,
                current_level=levels.get(best.skill_code, 0),
                target_level=best.target_level,
            )
        )
    return units
