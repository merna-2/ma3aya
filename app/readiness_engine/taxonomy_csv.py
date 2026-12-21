"""Dev/test loader for Aya's taxonomy CSVs.

This is NOT the production DB adapter (Phase 5, blocked on Q3/Q5). It reads
the same CSV files that ``load_taxonomy.py`` seeds into the database.
"""

from __future__ import annotations

import csv
from pathlib import Path

from .errors import InvalidDataError
from .models import DemandTable, Requirement, Track


def _rows(directory: Path, name: str) -> list[dict[str, str]]:
    with open(directory / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_skill_names(directory: Path) -> dict[str, str]:
    return {r["skill_code"]: r["name"] for r in _rows(directory, "skills.csv")}


def load_track(directory: Path, career_code: str) -> Track | None:
    """Track with its requirements in CSV order, or None if the code is unknown."""
    careers = {r["career_code"]: r for r in _rows(directory, "careers.csv")}
    if career_code not in careers:
        return None
    flag = careers[career_code].get("is_active")
    if flag not in ("0", "1"):  # same rule as Aya's validator
        raise InvalidDataError(f"career {career_code}: is_active must be 0 or 1, got {flag!r}")
    reqs = [
        Requirement(
            skill_code=r["skill_code"],
            requirement_type=r["requirement_type"],
            target_level=int(r["target_level"]),
            alternative_group=r["alternative_group"] or None,
        )
        for r in _rows(directory, "career_required_skills.csv")
        if r["career_code"] == career_code
    ]
    return Track(
        career_code=career_code,
        name=careers[career_code]["name"],
        is_active=flag == "1",
        requirements=tuple(reqs),
    )


def load_demand(directory: Path, career_code: str) -> DemandTable | None:
    """Demand for one track from ``career_skill_demand.csv`` (Q8, decided 2026-12-15).

    demand_score = share of the track's job postings that require the skill, 0..1
    (Aya's DDL: NUMERIC(4,3), CHECK 0..1). Aya leaves a track's scores empty until it
    has at least 30 postings (D-C9), so:
    - every score empty  -> None: the engine uses the default demand
    - every score filled -> DemandTable; the engine validates 0..1
    - partly filled      -> InvalidDataError (never mixed with defaults; O-2)
    """
    rows = [r for r in _rows(directory, "career_skill_demand.csv") if r["career_code"] == career_code]
    filled = [r for r in rows if r["demand_score"].strip()]
    if not filled:
        return None
    if len(filled) != len(rows):
        raise InvalidDataError(f"career_skill_demand is only partly filled for {career_code}")
    sources = {r["source"] for r in rows}
    source = sources.pop() if len(sources) == 1 else "mixed"
    return DemandTable(source=source, values={r["skill_code"]: float(r["demand_score"]) for r in rows})
