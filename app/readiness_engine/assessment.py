"""Assessment score (spec §1.3): difficulty-weighted % correct over the
attempt's own maximum points (no hard-coded 18)."""

from __future__ import annotations

from .config import DIFFICULTY_POINTS
from .models import AssessmentAttempt


def max_points(attempt: AssessmentAttempt) -> int:
    return sum(DIFFICULTY_POINTS[i.difficulty] for i in attempt.items)


def earned_points(attempt: AssessmentAttempt) -> int:
    return sum(DIFFICULTY_POINTS[i.difficulty] for i in attempt.items if i.is_correct)


def assessment_score(attempt: AssessmentAttempt) -> float:
    """Unrounded score in [0, 100]. Caller validates the attempt first."""
    return 100.0 * earned_points(attempt) / max_points(attempt)
