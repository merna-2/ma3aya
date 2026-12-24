"""Compute career_skill_demand.csv from the job-postings dataset (Q8 / D-C9).

demand(track, skill) = postings of that track whose `required_skills` contain the
skill / all postings of that track, a ratio 0..1 rounded half-up to 3 decimals
(Aya's DDL: NUMERIC(4,3), CHECK 0..1).

Postings are filtered first (D-C13): only experience levels entry / junior / mid
(senior and unspecified are dropped, because Ma3aya measures students and new
graduates; a title that says Senior / Sr. / Lead / Principal / Staff counts as senior whatever
`experience_level` says, D-C14 as amended 2026-12-21), then at most 3 postings per company per track (the most recent ones,
by posted_at, else date_collected, then posting_id). Both limits are options.
A posting whose `required_skills` is empty is dropped before both (D-C18): it carries no skill
evidence, so counting it would only lower every ratio of its track.

A track is filled only when it has at least --min-postings postings AFTER the
filters (default 30, D-C9); otherwise every row of that track stays empty with source "default", so
the engine keeps the default demand. A track is filled completely or not at all.
Required skills that no posting mentions get 0.000 — a real measurement, not a gap.

Usage
    python scripts/readiness/compute_demand.py POSTINGS.csv data/taxonomy --out career_skill_demand.csv
    python scripts/readiness/compute_demand.py POSTINGS.csv data/taxonomy --preview   # compare only, writes nothing

Standard library only. Reads only `track`, `required_skills`, `experience_level`,
`job_title` (seniority words only), `company`, `posted_at`, `date_collected` and `posting_id` from the postings (the
analysis use the dataset report allows; no posting text is copied).
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

DEFAULT_DEMAND = {"must_have": 1.0, "should_have": 0.6, "nice_to_have": 0.3}  # readiness config D-P3
MIN_POSTINGS = 30
LEVELS = ("entry", "junior", "mid")  # D-C13
MAX_PER_COMPANY = 3  # D-C13
REQUIRED_COLUMNS = {"posting_id", "track", "required_skills", "experience_level", "company"}
# D-C14 as amended (Merna, 2026-12-21): the title decides first when it states seniority;
# stated years of experience decide only when the title does not.
SENIOR_TITLE = re.compile(r"\b(?:senior|sr\.?|lead|principal|staff)\b", re.IGNORECASE)


def effective_level(row: dict[str, str]) -> str:
    """experience_level, except that a Senior/Sr./Lead/Principal/Staff title is always senior."""
    if SENIOR_TITLE.search(row.get("job_title") or ""):
        return "senior"
    return row["experience_level"].strip().lower()


def has_skills(row: dict[str, str]) -> bool:
    """D-C18: a posting with an empty `required_skills` is not evidence for any skill."""
    return any(c.strip() for c in (row.get("required_skills") or "").split(";"))


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def ratio(count: int, total: int) -> str:
    return str(Decimal(count / total).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))


def _recency(row: dict[str, str]) -> str:
    return (row.get("posted_at") or "").strip() or (row.get("date_collected") or "").strip()


def filter_postings(
    postings: list[dict[str, str]], levels: tuple[str, ...] = LEVELS, max_per_company: int = MAX_PER_COMPANY
) -> list[dict[str, str]]:
    """D-C18: drop postings with no required skills. D-C13: keep the given experience levels,
    then at most max_per_company postings per (track, company), most recent first.
    max_per_company = 0 means no cap."""
    wanted = {lv.strip().lower() for lv in levels}
    kept = [r for r in postings if has_skills(r) and effective_level(r) in wanted]
    if max_per_company <= 0:
        return kept
    kept.sort(key=lambda r: r["posting_id"])
    kept.sort(key=_recency, reverse=True)
    seen: Counter[tuple[str, str]] = Counter()
    out = []
    for r in kept:
        key = (r["track"].strip(), " ".join(r["company"].lower().split()))
        if seen[key] < max_per_company:
            seen[key] += 1
            out.append(r)
    return sorted(out, key=lambda r: r["posting_id"])


def count_postings(postings: list[dict[str, str]]) -> tuple[Counter[str], Counter[tuple[str, str]]]:
    per_track: Counter[str] = Counter()
    per_pair: Counter[tuple[str, str]] = Counter()
    for row in postings:
        track = row["track"].strip()
        per_track[track] += 1
        codes = {c.strip() for c in row["required_skills"].split(";") if c.strip()}
        for code in codes:  # a skill counts once per posting
            per_pair[(track, code)] += 1
    return per_track, per_pair


def build_rows(
    requirements: list[dict[str, str]],
    per_track: Counter[str],
    per_pair: Counter[tuple[str, str]],
    min_postings: int,
    source: str,
) -> list[dict[str, str]]:
    rows = []
    for req in requirements:
        track, skill = req["career_code"], req["skill_code"]
        n = per_track.get(track, 0)
        if n >= min_postings:
            rows.append(
                {
                    "career_code": track,
                    "skill_code": skill,
                    "demand_score": ratio(per_pair.get((track, skill), 0), n),
                    "source": source,
                }
            )
        else:
            rows.append({"career_code": track, "skill_code": skill, "demand_score": "", "source": "default"})
    return rows


def preview(
    requirements: list[dict[str, str]],
    per_track: Counter[str],
    per_pair: Counter[tuple[str, str]],
    min_postings: int,
    raw_per_track: Counter[str] | None = None,
) -> str:
    lines = ["PREVIEW ONLY: market share vs. the default demand the engine uses today. Nothing is written.", ""]
    tracks = sorted({r["career_code"] for r in requirements})
    for track in tracks:
        n = per_track.get(track, 0)
        state = "would be filled" if n >= min_postings else f"stays default (needs {min_postings})"
        before = f" ({raw_per_track.get(track, 0)} before the D-C13 filters)" if raw_per_track is not None else ""
        lines.append(f"{track}: {n} postings{before} — {state}")
        lines.append(f"  {'skill':24} {'type':13} {'default':>7} {'market':>7}")
        for r in (r for r in requirements if r["career_code"] == track):
            share = ratio(per_pair.get((track, r["skill_code"]), 0), n) if n else "-"
            lines.append(
                f"  {r['skill_code']:24} {r['requirement_type']:13} "
                f"{DEFAULT_DEMAND[r['requirement_type']]:>7.1f} {share:>7}"
            )
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("postings", type=Path)
    p.add_argument("taxonomy", type=Path, help="folder with career_required_skills.csv")
    p.add_argument("--out", type=Path)
    p.add_argument("--min-postings", type=int, default=MIN_POSTINGS)
    p.add_argument("--source", help="label written to `source` for filled rows (default: postings file name)")
    p.add_argument("--preview", action="store_true")
    p.add_argument("--levels", default=",".join(LEVELS), help="experience levels to keep (D-C13)")
    p.add_argument("--max-per-company", type=int, default=MAX_PER_COMPANY, help="0 = no cap (D-C13)")
    args = p.parse_args(argv)

    postings = read_csv(args.postings)
    missing = REQUIRED_COLUMNS - set(postings[0] if postings else {})
    if missing:
        print(f"ERROR: postings file lacks columns {sorted(missing)}", file=sys.stderr)
        return 2
    requirements = read_csv(args.taxonomy / "career_required_skills.csv")
    raw_per_track, _ = count_postings(postings)
    postings = filter_postings(postings, tuple(args.levels.split(",")), args.max_per_company)
    per_track, per_pair = count_postings(postings)

    if args.preview:
        print(preview(requirements, per_track, per_pair, args.min_postings, raw_per_track))
        return 0
    if args.out is None:
        print("ERROR: give --out FILE, or --preview", file=sys.stderr)
        return 2
    rows = build_rows(requirements, per_track, per_pair, args.min_postings, args.source or args.postings.stem)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["career_code", "skill_code", "demand_score", "source"])
        w.writeheader()
        w.writerows(rows)
    filled = sorted({r["career_code"] for r in rows if r["demand_score"]})
    print(f"Wrote {len(rows)} rows to {args.out}. Filled tracks: {filled or 'none (all below threshold)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
