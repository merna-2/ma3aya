"""Score formulas (spec §2.2–§2.5). All values unrounded."""

from __future__ import annotations

from collections.abc import Sequence

from .config import (
    ALPHA_GENERAL,
    BETA_ROLE_FIT,
    W_ASSESSMENT,
    W_CV_SCORE,
    W_SKILL_COVERAGE,
)
from .errors import InvalidDataError
from .models import Unit


def skill_coverage(units: Sequence[Unit]) -> float:
    """100 × Σ w·coverage / Σ w (spec §2.2)."""
    total_w = sum(u.weight for u in units)
    if total_w == 0:  # unreachable for non-empty validated requirements (w >= 1)
        raise InvalidDataError("sum of requirement weights is zero")
    return 100.0 * sum(u.weight * u.coverage for u in units) / total_w


def role_fit(units: Sequence[Unit]) -> float:
    """100 × Σ d·coverage / Σ d (spec §2.4)."""
    total_d = sum(u.demand for u in units)
    if total_d == 0:  # possible only with an all-zero real demand table (O-2)
        raise InvalidDataError("sum of demand is zero; role_fit undefined")
    return 100.0 * sum(u.demand * u.coverage for u in units) / total_d


def general_rule_based(skill_cov: float, cv_score: int, assessment: float) -> float:
    """Transparent rule-based general score (spec §2.3, D-P1 provisional).

    This is NOT the Random Forest classifier of master spec §4.4 (SUP-1).
    """
    return W_SKILL_COVERAGE * skill_cov + W_CV_SCORE * cv_score + W_ASSESSMENT * assessment


def final_raw(general: float, role_fit_value: float) -> float:
    """0.70 × general + 0.30 × role_fit, unrounded (spec §2.5)."""
    return ALPHA_GENERAL * general + BETA_ROLE_FIT * role_fit_value
