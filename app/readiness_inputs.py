"""Turn backend rows into the readiness engine's input (spec readiness-0.3, v0.3.8).

Pure functions over row objects (duck-typed: anything with the named attributes),
so they are unit-tested without a database. No SQLAlchemy import here.
"""

from collections.abc import Iterable
from typing import Any

from app.readiness_engine import (
    AssessmentAttempt,
    AssessmentItem,
    CvSource,
    DemandTable,
    InvalidDataError,
    Requirement,
    StudentSkill,
)

# question_level is stored at submit time from the question's difficulty (migration 0005).
DIFFICULTY_BY_LEVEL = {1: "easy", 2: "medium", 3: "hard"}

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
    """Assessment skill evidence (D-C8 / Q9): assessment_level only.
    Never roadmap_level or the merged `level`: marking a roadmap step completed
    sets roadmap_level to the target with no evidence. CV evidence comes from
    cv_skills_from_rows (S4 / D13: cv_level is stored with the CV analysis).
    """
    return tuple(StudentSkill(skill_code=r.skill_id, level=r.assessment_level, source="ASSESSMENT") for r in rows)


def cv_skills_from_rows(rows: Iterable[Any]) -> tuple[StudentSkill, ...]:
    """CV skill evidence: rows of cv_skills (skill_id, cv_level) from the latest DONE analysis."""
    return tuple(StudentSkill(skill_code=r.skill_id, level=r.cv_level, source="CV") for r in rows)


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


def cv_score_from_analyses(rows: Iterable[Any]) -> int | None:
    """The CV score readiness uses: the overall score of the student's latest analysis
    that has one (D-C12 / N1). A DONE-with-partial-evaluation analysis has no overall
    score and is skipped, so it never replaces the last valid score; failed analyses
    have none either. None when no analysis has a score (-> 409 NO_CV_SCORE).

    Rows need `overall_score` and a sort key `finished_at` (ties broken by `id`).
    Column names are a proposal until migration for the CV tables lands (S3).
    """
    latest = _latest_scored(rows)
    if latest is None:
        return None
    score = latest.overall_score
    if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 100:
        raise InvalidDataError("cv overall_score must be an int in 0..100")
    return score


def cv_source_from_analyses(rows: Iterable[Any]) -> CvSource | None:
    """Which analysis that score came from (D-C15): its id and finished_at, so the
    interface can say "from your CV analyzed on <date>". Same row as
    cv_score_from_analyses picks."""
    latest = _latest_scored(rows)
    return None if latest is None else CvSource(cv_id=latest.id, analyzed_at=latest.finished_at)


def _latest_scored(rows: Iterable[Any]) -> Any:
    scored = [r for r in rows if r.overall_score is not None]
    return max(scored, key=lambda r: (r.finished_at, r.id)) if scored else None

