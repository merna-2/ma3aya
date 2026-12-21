"""Checks on Aya's updated taxonomy (careers.is_active, career_skill_demand)."""

from __future__ import annotations

import csv
import shutil
from pathlib import Path

import pytest
from engine_helpers import TAXONOMY, load_fixtures, make_input

from app.readiness_engine import EmployabilityEngine, InvalidDataError, ReadinessError
from app.readiness_engine.taxonomy_csv import load_demand, load_track

TRACKS = ["backend", "frontend", "data_ai", "mobile", "devops_cloud"]
B = next(c for c in load_fixtures()["cases"] if c["id"] == "B_backend_medium")


def _copy_with_careers(tmp_path: Path, is_active: str) -> Path:
    d = tmp_path / "tax"
    shutil.copytree(TAXONOMY, d)
    rows = list(csv.DictReader(open(d / "careers.csv", newline="", encoding="utf-8")))
    for r in rows:
        if r["career_code"] == "backend":
            r["is_active"] = is_active
    with open(d / "careers.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return d


@pytest.mark.parametrize("track_id", TRACKS)
def test_all_seed_tracks_active(track_id: str) -> None:
    track = load_track(TAXONOMY, track_id)
    assert track is not None and track.is_active


@pytest.mark.parametrize("track_id", TRACKS)
def test_demand_is_all_default_so_engine_uses_default(track_id: str) -> None:
    assert load_demand(TAXONOMY, track_id) is None


def test_demand_covers_every_requirement() -> None:
    req = {(r["career_code"], r["skill_code"]) for r in csv.DictReader(open(TAXONOMY / "career_required_skills.csv"))}
    dem = {(r["career_code"], r["skill_code"]) for r in csv.DictReader(open(TAXONOMY / "career_skill_demand.csv"))}
    assert req == dem


def test_alternative_group_members_share_type_and_target() -> None:
    groups: dict[tuple[str, str], set[tuple[str, str]]] = {}
    for r in csv.DictReader(open(TAXONOMY / "career_required_skills.csv")):
        if r["alternative_group"]:
            groups.setdefault((r["career_code"], r["alternative_group"]), set()).add(
                (r["requirement_type"], r["target_level"])
            )
    assert groups and all(len(v) == 1 for v in groups.values())


def test_inactive_track_from_csv_is_not_supported(tmp_path: Path) -> None:
    d = _copy_with_careers(tmp_path, "0")
    track = load_track(d, "backend")
    assert track is not None and not track.is_active
    with pytest.raises(ReadinessError) as exc:
        EmployabilityEngine().compute(make_input(B, track=track))
    assert (exc.value.http_status, exc.value.code) == (409, "TRACK_NOT_SUPPORTED")


def test_bad_is_active_value_is_data_error(tmp_path: Path) -> None:
    with pytest.raises(InvalidDataError):
        load_track(_copy_with_careers(tmp_path, "yes"), "backend")


def _demand_copy(tmp_path: Path, fill: str) -> Path:
    """Copy of the taxonomy with backend's demand filled: 'all' or 'one' skill."""
    d = tmp_path / "tax"
    shutil.copytree(TAXONOMY, d)
    rows = list(csv.DictReader(open(d / "career_skill_demand.csv", newline="", encoding="utf-8")))
    backend = [r for r in rows if r["career_code"] == "backend"]
    for i, r in enumerate(backend if fill == "all" else backend[:1]):
        r["demand_score"] = "0.8" if i == 0 else "0.4"
        r["source"] = "job_postings_2026_12"
    with open(d / "career_skill_demand.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return d


def test_filled_demand_is_used_as_share_of_postings(tmp_path: Path) -> None:
    table = load_demand(_demand_copy(tmp_path, "all"), "backend")
    assert table is not None and table.source == "job_postings_2026_12"
    assert len(table.values) == 20 and table.values["python"] in (0.8, 0.4)
    r = EmployabilityEngine().compute(make_input(B, skill_demand=table))
    assert r.demand_source == "job_postings_2026_12"


def test_partly_filled_demand_is_a_data_error(tmp_path: Path) -> None:
    with pytest.raises(InvalidDataError):
        load_demand(_demand_copy(tmp_path, "one"), "backend")
