"""Shared helpers: build engine inputs from the spec §3.1 fixture format."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.readiness_engine import (  # noqa: E402
    AssessmentAttempt,
    AssessmentItem,
    EmployabilityEngine,
    ReadinessInput,
    StudentSkill,
)
from app.readiness_engine.taxonomy_csv import load_skill_names, load_track  # noqa: E402

TAXONOMY = ROOT / "migrations" / "data" / "0005_aya_taxonomy"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "readiness_v0_3_fixtures.json"
FIXED_NOW = datetime(2026, 12, 11, 19, 50, 0, tzinfo=timezone.utc)


def load_fixtures() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(FIXTURES.read_text(encoding="utf-8"))
    return data


def attempt_from_spec(track_id: str, spec: dict[str, list[int]]) -> AssessmentAttempt:
    """``{"easy": [correct, total], ...}`` → items (correct first, then wrong)."""
    items: list[AssessmentItem] = []
    for difficulty, (correct, total) in spec.items():
        for i in range(total):
            items.append(AssessmentItem(f"{difficulty}-{i}", difficulty, i < correct))
    return AssessmentAttempt(track_id=track_id, items=tuple(items))


def skills_from_spec(skills: dict[str, int], source: str = "CV") -> tuple[StudentSkill, ...]:
    return tuple(StudentSkill(code, level, source) for code, level in skills.items())


def make_input(case: dict[str, Any], **overrides: Any) -> ReadinessInput:
    track_id = case["track_id"]
    fields: dict[str, Any] = {
        "track_id": track_id,
        "track": load_track(TAXONOMY, track_id) if track_id else None,
        "cv_score": case["cv_score"],
        "assessment": attempt_from_spec(track_id, case["assessment"]),
        "student_skills": skills_from_spec(case["skills"]),
        "skill_names": load_skill_names(TAXONOMY),
    }
    fields.update(overrides)
    return ReadinessInput(**fields)


@pytest.fixture(scope="session")
def fixtures() -> dict[str, Any]:
    return load_fixtures()


@pytest.fixture(scope="session")
def cases(fixtures: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {c["id"]: c for c in fixtures["cases"]}


@pytest.fixture()
def engine() -> EmployabilityEngine:
    return EmployabilityEngine(clock=lambda: FIXED_NOW)
