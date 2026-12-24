"""Typed input/output structures (spec §1, §2, §5). Plain data, no I/O."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime

# ---------------------------------------------------------------- inputs


@dataclass(frozen=True)
class Requirement:
    """One row of ``career_required_skills`` for a track (order matters)."""

    skill_code: str
    requirement_type: str  # must_have | should_have | nice_to_have
    target_level: int  # 1..3
    alternative_group: str | None = None


@dataclass(frozen=True)
class Track:
    career_code: str
    name: str
    is_active: bool
    requirements: Sequence[Requirement]


@dataclass(frozen=True)
class StudentSkill:
    skill_code: str
    level: int  # 0..3
    source: str  # CV | ASSESSMENT


@dataclass(frozen=True)
class AssessmentItem:
    question_code: str
    difficulty: str  # easy | medium | hard
    is_correct: bool  # unanswered questions in a completed attempt = False


@dataclass(frozen=True)
class AssessmentAttempt:
    """Latest *completed* attempt; the adapter must only pass completed ones."""

    track_id: str
    items: Sequence[AssessmentItem]


@dataclass(frozen=True)
class DemandTable:
    """Per-skill demand in [0, 1] with a label for ``demand_source``.

    Not available in v1 (spec §1.1 row 6); when ``None`` the engine uses the
    provisional default demand by requirement type.
    """

    source: str
    values: Mapping[str, float]


@dataclass(frozen=True)
class CvSource:
    """Which CV analysis the cv_score came from (D-C15), so the interface can say
    "from your CV analyzed on <date>" without computing anything."""

    cv_id: str | int
    analyzed_at: datetime  # timezone-aware


@dataclass(frozen=True)
class ReadinessInput:
    """Everything the engine needs, already fetched by the caller.

    ``track`` is ``None`` when ``track_id`` does not exist in ``careers``.
    ``student_skills`` is the full StudentSkill set for the student (all
    sources); an empty sequence means "no records" (spec §1.4).
    """

    track_id: str | None
    track: Track | None
    cv_score: int | None
    assessment: AssessmentAttempt | None
    student_skills: Sequence[StudentSkill]
    skill_names: Mapping[str, str]  # skill catalog: code -> display name
    skill_demand: DemandTable | None = None
    cv_source: CvSource | None = None  # None -> "cv_source": null in the response


# ---------------------------------------------------------------- internals


@dataclass(frozen=True)
class Unit:
    """A requirement unit (spec §2.1). Alternative groups are one unit."""

    key: str  # skill_code, or alternative_group name
    alternative_group: str | None
    requirement_type: str  # type carrying the max weight
    weight: int
    demand: float
    coverage: float  # 0..1, unrounded
    representative_skill: str  # member with highest coverage (first on tie)
    current_level: int
    target_level: int


# ---------------------------------------------------------------- outputs


@dataclass(frozen=True)
class SkillItem:
    unit_key: str
    skill_code: str
    skill_name: str
    alternative_group: str | None
    requirement_type: str
    current_level: int
    target_level: int
    coverage: float  # unrounded


@dataclass(frozen=True)
class NextAction:
    type: str  # improve_skill | maintain
    message: str
    skill: SkillItem | None = None


@dataclass(frozen=True)
class RawScores:
    """Unrounded component values (used by tests with tolerance 1e-6)."""

    skill_coverage: float
    assessment_score: float
    general: float
    role_fit: float
    final: float


@dataclass(frozen=True)
class ReadinessResult:
    track_id: str
    track_name: str
    cv_score: int
    raw: RawScores
    employability_score: int
    units: Sequence[Unit]
    strengths: Sequence[SkillItem]
    skill_gaps: Sequence[SkillItem]
    next_action: NextAction
    explanation: str
    demand_source: str
    generated_at: datetime
    warnings: Sequence[str] = field(default_factory=tuple)
    cv_source: CvSource | None = None
