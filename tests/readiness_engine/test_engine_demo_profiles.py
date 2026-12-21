"""tools/demo_profiles.py: every demo profile passes its sanity checks (spec §4.3)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "readiness"))
import demo_profiles as dp  # noqa: E402

from app.readiness_engine import EmployabilityEngine  # noqa: E402


@pytest.mark.parametrize("profile", dp.PROFILES, ids=lambda p: p.key)
def test_profile_passes_sanity_checks(profile: dp.Profile) -> None:
    score, failures = dp.check(EmployabilityEngine(), profile)
    assert failures == []
    assert 0 <= score <= 100


def test_profiles_matching_spec_examples_keep_their_scores() -> None:
    by_key = {p.key: p for p in dp.PROFILES}
    engine = EmployabilityEngine()
    assert dp.check(engine, by_key["p1"])[0] == 88  # spec Example A
    assert dp.check(engine, by_key["p4"])[0] == 68  # spec Example D
