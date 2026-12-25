"""tools/compute_demand.py on a small synthetic postings file (no real postings are stored here)."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest
from engine_helpers import TAXONOMY

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "readiness"))
import compute_demand as cd  # noqa: E402

from app.readiness_engine import EmployabilityEngine  # noqa: E402
from app.readiness_engine.taxonomy_csv import load_demand  # noqa: E402


def _postings(path: Path, rows: list[tuple[str, str]], level: str = "junior") -> Path:
    """Synthetic postings; every row its own company so the per-company cap never bites."""
    out = path / "postings.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["posting_id", "track", "required_skills", "experience_level", "company", "posted_at"])
        for i, (track, skills) in enumerate(rows):
            w.writerow([f"p{i:03d}", track, skills, level, f"Company {i}", "2026-12-01"])
    return out


def _row(pid: str, level: str, company: str, posted: str, track: str = "backend") -> dict[str, str]:
    return {"posting_id": pid, "track": track, "required_skills": "python", "experience_level": level,
            "company": company, "posted_at": posted, "date_collected": "2026-12-16"}


def _read(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_ratio_is_half_up_to_three_decimals() -> None:
    assert cd.ratio(1, 3) == "0.333"
    assert cd.ratio(2, 3) == "0.667"
    assert cd.ratio(1, 8) == "0.125"
    assert cd.ratio(0, 15) == "0.000"


def test_below_threshold_keeps_every_row_default(tmp_path: Path) -> None:
    postings = _postings(tmp_path, [("backend", "python; git")] * 29)
    out = tmp_path / "demand.csv"
    assert cd.main([str(postings), str(TAXONOMY), "--out", str(out)]) == 0
    rows = _read(out)
    assert len(rows) == 85  # one per requirement, same pairs as Aya's file
    assert all(r["demand_score"] == "" and r["source"] == "default" for r in rows)


def test_track_at_threshold_is_filled_completely(tmp_path: Path) -> None:
    rows = [("backend", "python; git; python")] * 10 + [("backend", "git")] * 20 + [("unknown", "python")] * 5
    out = tmp_path / "demand.csv"
    assert cd.main([str(_postings(tmp_path, rows)), str(TAXONOMY), "--out", str(out), "--source", "jobs_v4"]) == 0
    backend = {r["skill_code"]: r for r in _read(out) if r["career_code"] == "backend"}
    assert backend["python"]["demand_score"] == "0.333"  # counted once per posting, unknown track ignored
    assert backend["git"]["demand_score"] == "1.000"
    assert backend["auth_jwt"]["demand_score"] == "0.000"  # never mentioned: a real 0, not a gap
    assert {r["source"] for r in backend.values()} == {"jobs_v4"}
    assert all(r["demand_score"] == "" for r in _read(out) if r["career_code"] != "backend")


def test_output_feeds_the_engine(tmp_path: Path) -> None:
    import shutil

    from engine_helpers import load_fixtures, make_input

    rows = [("backend", "python; docker; rest_api")] * 30
    tax = tmp_path / "tax"
    shutil.copytree(TAXONOMY, tax)
    assert cd.main([str(_postings(tmp_path, rows)), str(tax), "--out", str(tax / "career_skill_demand.csv")]) == 0
    table = load_demand(tax, "backend")
    assert table is not None and table.values["python"] == 1.0 and table.values["git"] == 0.0
    case = next(c for c in load_fixtures()["cases"] if c["id"] == "B_backend_medium")
    result = EmployabilityEngine().compute(make_input(case, skill_demand=table))
    assert result.demand_source == "postings"
    assert 0.0 <= result.raw.role_fit <= 100.0


def test_seniority_filter_keeps_entry_junior_mid_only() -> None:
    rows = [_row("a", "senior", "A", ""), _row("b", "Junior", "B", ""), _row("c", "mid", "C", ""),
            _row("d", "unspecified", "D", ""), _row("e", "entry", "E", "")]
    assert [r["posting_id"] for r in cd.filter_postings(rows)] == ["b", "c", "e"]


def test_senior_title_counts_as_senior_whatever_the_level_says() -> None:
    """D-C14 as amended (2026-12-21): "Senior X, 3+ years" is senior, not mid."""
    titles = {"a": "Senior Backend Engineer", "b": "Sr. Data Engineer", "c": "Tech Lead", "f": "Staff Backend Engineer", "d": "Backend Engineer",
              "e": "Leadership Program Associate"}
    rows = [dict(_row(pid, "mid", pid.upper(), ""), job_title=t) for pid, t in titles.items()]
    assert [r["posting_id"] for r in cd.filter_postings(rows)] == ["d", "e"]
    assert cd.effective_level(_row("x", "Junior", "X", "")) == "junior"   # no job_title column: level as given


def test_company_cap_keeps_three_most_recent_per_track() -> None:
    rows = [_row(f"p{i}", "mid", " Integrant ", f"2026-0{i}-01") for i in range(1, 6)]
    rows.append(_row("p9", "mid", "integrant", "2026-01-01", track="data_ai"))  # other track: own cap
    kept = cd.filter_postings(rows)
    assert [r["posting_id"] for r in kept] == ["p3", "p4", "p5", "p9"]
    assert len(cd.filter_postings(rows, max_per_company=0)) == 6


def test_posting_without_skills_is_dropped_before_the_company_cap() -> None:   # D-C18
    rows = [_row(f"p{i}", "mid", "Integrant", f"2026-0{i}-01") for i in range(1, 5)]
    rows[3]["required_skills"] = " ; "            # the newest posting has no skills
    kept = cd.filter_postings(rows)
    assert [r["posting_id"] for r in kept] == ["p1", "p2", "p3"]   # it does not take a company slot


def test_postings_without_skills_do_not_count_toward_the_threshold(tmp_path: Path) -> None:   # D-C18
    out = tmp_path / "demand.csv"
    rows = [("backend", "python")] * 29 + [("backend", "")] * 5
    assert cd.main([str(_postings(tmp_path, rows)), str(TAXONOMY), "--out", str(out)]) == 0
    assert all(r["demand_score"] == "" for r in _read(out) if r["career_code"] == "backend")  # 29 < 30


def test_threshold_counts_after_the_filters(tmp_path: Path) -> None:
    out = tmp_path / "demand.csv"
    senior = _postings(tmp_path, [("backend", "python")] * 40, level="senior")
    assert cd.main([str(senior), str(TAXONOMY), "--out", str(out)]) == 0
    assert all(r["demand_score"] == "" for r in _read(out))  # 40 senior postings -> 0 kept -> default


def test_missing_columns_are_reported(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_text("posting_id,title\np1,x\n", encoding="utf-8")
    assert cd.main([str(bad), str(TAXONOMY), "--preview"]) == 2
    assert "required_skills" in capsys.readouterr().err
