"""Turn backend rows into the readiness engine's input (spec readiness-0.3, v0.3.4).

Pure functions over row objects (duck-typed: anything with the named attributes),
so they are unit-tested without a database. No SQLAlchemy import here.
"""

from collections.abc import Iterable
from typing import Any

from app.readiness_engine import (
    AssessmentAttempt,
    AssessmentItem,
    DemandTable,
    InvalidDataError,
    Requirement,
    StudentSkill,
)

# question_level is stored at submit time from the question's difficulty (migration 0005).
DIFFICULTY_BY_LEVEL = {1: "easy", 2: "medium", 3: "hard"}

# Engine prerequisite names -> the action keys this backend already returns in
# `missing_prerequisites` (U-2 pending). Remove when the team picks one form.
def requirements_from_rows(rows: Iterable[Any]) -> tuple[Requirement, ...]:
    """Current-catalog requirements only, in catalog order (same rule as gap.py).

    Legacy rows keep catalog_position = NULL and have no requirement_type.
    """
    current = sorted((r for r in rows if r.catalog_position is not None), key=lambda r: r.catalog_position)
    return tuple(
        Requirement(
            skill_code=r.skill_id,
            requirement_type=r.requirement_type,
            target_level=r.required_level,
            alternative_group=r.alternative_group or None,
        )
        for r in current
    )


def assessment_from_results(track_id: str, results: Iterable[Any]) -> AssessmentAttempt:
    """Per-question evidence of the latest submitted attempt for this track."""
    items = []
    for r in sorted(results, key=lambda r: r.question_id):
        difficulty = DIFFICULTY_BY_LEVEL.get(r.question_level)
        if difficulty is None:
            raise InvalidDataError(f"question {r.question_id!r} has level {r.question_level!r}")
        items.append(AssessmentItem(question_code=r.question_id, difficulty=difficulty, is_correct=r.is_correct))
    return AssessmentAttempt(track_id=track_id, items=tuple(items))


def student_skills_from_rows(rows: Iterable[Any]) -> tuple[StudentSkill, ...]:
    """Skill evidence by source (D-C8 / Q9).

    Uses assessment_level and, once Nayera's migration adds it, cv_level.
    Never roadmap_level or the merged `level`: marking a roadmap step completed
    sets roadmap_level to the target with no evidence.
    """
    skills = []
    for r in rows:
        skills.append(StudentSkill(skill_code=r.skill_id, level=r.assessment_level, source="ASSESSMENT"))
        cv_level = getattr(r, "cv_level", None)  # column proposed in S4; absent until then
        if cv_level is not None:
            skills.append(StudentSkill(skill_code=r.skill_id, level=cv_level, source="CV"))
    return tuple(skills)


def demand_from_rows(rows: Iterable[Any]) -> DemandTable | None:
    """None while every demand_score is NULL (engine then uses the default demand).

    A partly filled table is a data error (open item O-2), never silently mixed.
    """
    rows = list(rows)
    filled = [r for r in rows if r.demand_score is not None]
    if not filled:
        return None
    if len(filled) != len(rows):
        raise InvalidDataError("career_skill_demand is only partly filled for this track")
    sources = {r.source for r in rows}
    source = sources.pop() if len(sources) == 1 else "mixed"
    return DemandTable(source=source, values={r.skill_id: float(r.demand_score) for r in rows})
