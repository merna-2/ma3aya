"""Half-up rounding (spec §0).

Python's built-in ``round`` uses banker's rounding (``round(52.5) == 52``),
which the spec forbids. Floats are converted through ``repr`` so the decimal
value a human reads (e.g. ``52.5``) is the one rounded.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from .config import TIE_DECIMALS


def half_up(value: float, decimals: int = 0) -> float:
    """Round ``value`` to ``decimals`` places, ties going up (52.5 → 53).

    Implemented with ``ROUND_HALF_UP`` (ties away from zero); every score in
    this engine is non-negative, so that is exactly half-up.
    """
    quantum = Decimal(1).scaleb(-decimals)
    return float(Decimal(repr(float(value))).quantize(quantum, rounding=ROUND_HALF_UP))


def half_up_int(value: float) -> int:
    return int(half_up(value, 0))


def tie_key(value: float) -> float:
    """Value used when comparing floats for ranking ties (spec §0: 6 decimals)."""
    return half_up(value, TIE_DECIMALS)
