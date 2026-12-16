"""Bias & Fairness Statement returned with every score (spec §4.1, canonical
English text, verbatim)."""

from __future__ import annotations

from typing import Final

from .config import BIAS_STATEMENT_VERSION

BIAS_STATEMENT_TEXT: Final = (
    "This Employability Score is an estimate of your current readiness for the selected track, "
    "based only on the skills, CV and assessment information you have given Ma3aya. It is not a "
    "probability of being hired and not a guarantee of employment. The scoring rules are initial "
    "values that have not yet been calibrated on data from Egyptian students or the Egyptian job "
    "market, and job-demand values are currently default estimates. Use the score to decide what "
    "to work on next, not to judge your worth."
)


def bias_statement() -> dict[str, str]:
    return {"version": BIAS_STATEMENT_VERSION, "text": BIAS_STATEMENT_TEXT}
