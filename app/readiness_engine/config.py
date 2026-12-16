"""Constants for the readiness engine (spec: docs/readiness_spec.md v0.3).

Every value tagged ``PROVISIONAL`` is a draft decision (D-P*) awaiting team or
supervisor confirmation. Change it here only after approval, and bump
FORMULA_VERSION when any formula input changes.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

FORMULA_VERSION: Final = "readiness-0.3"
BIAS_STATEMENT_VERSION: Final = "bfs-0.3"

# --- Final score (CONFIRMED, D-C2; master spec §4.4) -------------------------
ALPHA_GENERAL: Final = 0.70
BETA_ROLE_FIT: Final = 0.30

# --- General employability, rule-based (PROVISIONAL, D-P1) ------------------
# Provisional initial weights subject to calibration (master spec §13).
# NOT research-derived and NOT the Random Forest of master spec §4.4 (SUP-1).
W_SKILL_COVERAGE: Final = 0.40
W_CV_SCORE: Final = 0.30
W_ASSESSMENT: Final = 0.30

# Which general component feeds the final score. Only "rule_based" exists in
# this build; general_ml is not deployed (spec §6, SUP-1/2/3).
GENERAL_SOURCE: Final = "rule_based"
ML_COMPONENT_STATUS: Final = "not_deployed"

# --- Requirement weights (CONFIRMED by Aya 2026-12-15, Q1) ---------------------
REQUIREMENT_WEIGHTS: Final[Mapping[str, int]] = {
    "must_have": 3,
    "should_have": 2,
    "nice_to_have": 1,
}

# --- Default demand (PROVISIONAL, D-P3 — used until a track has >= 30 postings, D-C9) ---
DEFAULT_DEMAND: Final[Mapping[str, float]] = {
    "must_have": 1.0,
    "should_have": 0.6,
    "nice_to_have": 0.3,
}
DEFAULT_DEMAND_SOURCE: Final = "default"

# --- Assessment points per difficulty (spec §1.3) ---------------------------
DIFFICULTY_POINTS: Final[Mapping[str, int]] = {"easy": 1, "medium": 2, "hard": 3}

# --- Scales (spec §0) ---------------------------------------------------------
MIN_LEVEL: Final = 0
MAX_LEVEL: Final = 3
MIN_TARGET_LEVEL: Final = 1
MAX_TARGET_LEVEL: Final = 3
SKILL_SOURCES: Final = frozenset({"CV", "ASSESSMENT"})

# --- Ranking (PROVISIONAL, D-P7; spec §2.6) ---------------------------------
STRENGTH_MIN_COVERAGE: Final = 0.5
MAX_STRENGTHS: Final = 5
MAX_GAPS: Final = 5
TIE_DECIMALS: Final = 6

# --- Display rounding (spec §0) ---------------------------------------------
COMPONENT_DECIMALS: Final = 1
COVERAGE_DECIMALS: Final = 2

ROLE_FIT_METHOD: Final = "demand_weighted_skill_overlap"
SCORE_TYPE: Final = "rule_based"
