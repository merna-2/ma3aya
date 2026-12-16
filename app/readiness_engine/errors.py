"""Error types (spec §1.2, §5.1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ReadinessError(Exception):
    """A documented precondition failure. Maps 1:1 to the §5.4 error bodies."""

    http_status: int
    code: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return f"{self.http_status} {self.code}: {self.message}"


class InvalidDataError(ValueError):
    """Stored data violates the contract (e.g. level outside 0–3).

    Spec §1.1: this is a bug to fix, never clamped; the API answers
    ``500 INTERNAL_ERROR`` without exposing internal details.
    """
