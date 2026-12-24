"""Five demo student profiles across the tracks, plus sanity checks (spec §4.3).

The profiles are invented for the demo and the manual review; they are not real
students. Run:  python scripts/readiness/demo_profiles.py   (writes report/demo_profiles.md)

Checks run on every profile:
  * monotonic: raising any one required skill by one level never lowers the score
  * irrelevant skills: adding a skill the track does not require changes nothing
  * prerequisites: the same student without an assessment gets 409 NO_ASSESSMENT
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.readiness_engine import (  # noqa: E402
    AssessmentAttempt,
    AssessmentItem,
    EmployabilityEngine,
    ReadinessInput,
    StudentSkill,
    get_readiness,
)
from app.readiness_engine.taxonomy_csv import load_skill_names, load_track  # noqa: E402

TAX = ROOT / "migrations" / "data" / "0005_aya_taxonomy"
REPORT = ROOT / "docs" / "readiness" / "demo_profiles.md"


@dataclass(frozen=True)
class Profile:
    key: str
    title: str
    track: str
    cv_score: int
    answers: tuple[tuple[str, int, int], ...]  # (difficulty, correct, total)
    cv_skills: dict[str, int]
    assessment_skills: dict[str, int]


PROFILES = (
    Profile(
        "p1", "Backend, strong graduate (spec Example A)", "backend", 85,
        (("easy", 4, 4), ("medium", 4, 4), ("hard", 1, 2)),
        {"python": 2, "git": 2, "sql": 2, "rest_api": 2, "http_web": 2, "oop": 2, "fastapi": 2, "db_design": 2,
         "auth_jwt": 2, "linux_cli": 2, "dsa": 2, "unit_testing": 2, "web_security_basics": 2, "orm": 2,
         "docker": 1, "redis_caching": 1, "ci_cd": 1},
        {"rest_api": 3},
    ),
    Profile(
        "p2", "Frontend, junior with React projects", "frontend", 72,
        (("easy", 4, 4), ("medium", 3, 4), ("hard", 1, 2)),
        {"git": 2, "html_css": 2, "javascript": 2, "react": 2, "responsive_design": 2, "css_frameworks": 2,
         "rest_api": 2, "typescript": 1, "http_web": 1},
        {"html_css": 3, "javascript": 2},
    ),
    Profile(
        "p3", "Data & AI, second-year beginner", "data_ai", 45,
        (("easy", 2, 4), ("medium", 1, 4), ("hard", 0, 2)),
        {"python": 1, "sql": 1, "statistics": 1, "pandas_numpy": 1, "data_viz": 1, "git": 1},
        {"python": 1},
    ),
    Profile(
        "p4", "Mobile, Flutter developer (spec Example D)", "mobile", 70,
        (("easy", 4, 4), ("medium", 4, 4), ("hard", 0, 2)),
        {"mobile_fundamentals": 2, "oop": 2, "git": 2, "rest_api": 2, "mobile_state_nav": 1,
         "mobile_ui_guidelines": 1, "flutter_dart": 2, "android_kotlin": 1, "local_storage_offline": 1,
         "http_web": 2, "dsa": 1, "sql": 1},
        {},
    ),
    Profile(
        "p5", "DevOps, polished CV but weak assessment", "devops_cloud", 88,
        (("easy", 2, 4), ("medium", 0, 4), ("hard", 0, 2)),
        {"linux_cli": 2, "git": 2, "docker": 2, "ci_cd": 2, "cloud_basics": 2, "kubernetes": 2,
         "iac_terraform": 1, "python": 1},
        {"linux_cli": 1},
    ),
)


def build(p: Profile, extra: dict[str, int] | None = None, assessment: bool = True) -> ReadinessInput:
    items = tuple(AssessmentItem(f"{d}-{i}", d, i < c) for d, c, t in p.answers for i in range(t))
    skills = [StudentSkill(k, v, "CV") for k, v in p.cv_skills.items()]
    skills += [StudentSkill(k, v, "ASSESSMENT") for k, v in p.assessment_skills.items()]
    skills += [StudentSkill(k, v, "ASSESSMENT") for k, v in (extra or {}).items()]
    return ReadinessInput(
        track_id=p.track,
        track=load_track(TAX, p.track),
        cv_score=p.cv_score,
        assessment=AssessmentAttempt(p.track, items) if assessment else None,
        student_skills=tuple(skills),
        skill_names=load_skill_names(TAX),
    )


def effective(p: Profile) -> dict[str, int]:
    out = dict(p.cv_skills)
    for k, v in p.assessment_skills.items():
        out[k] = max(out.get(k, 0), v)
    return out


def raw_final(engine: EmployabilityEngine, inp: ReadinessInput) -> float:
    return engine.compute(inp).raw.final


def check(engine: EmployabilityEngine, p: Profile) -> tuple[int, list[str]]:
    """Return the score and a list of failed checks (empty = all passed).
    The checks compare unrounded finals, so a drop hidden by rounding still fails."""
    result = engine.compute(build(p))
    base = result.raw.final
    failures: list[str] = []
    track = load_track(TAX, p.track)
    assert track is not None
    levels = effective(p)
    for req in track.requirements:
        cur = levels.get(req.skill_code, 0)
        if cur >= 3:
            continue
        raised = replace(p, assessment_skills={**p.assessment_skills, req.skill_code: cur + 1})
        if raw_final(engine, build(raised)) < base:
            failures.append(f"monotonic: raising {req.skill_code} lowered the score")
    required = {r.skill_code for r in track.requirements}
    unrelated = next(c for c in sorted(load_skill_names(TAX)) if c not in required)
    if raw_final(engine, build(p, extra={unrelated: 3})) != base:
        failures.append(f"irrelevant skill {unrelated} changed the score")
    out = get_readiness(engine, build(p, assessment=False), lambda: None)
    if out.http_status != 409 or out.body["error"]["code"] != "NO_ASSESSMENT":
        failures.append("missing assessment did not return 409 NO_ASSESSMENT")
    return result.employability_score, failures


def main() -> int:
    engine = EmployabilityEngine()
    lines = [
        "# Demo profiles: five invented students (spec §4.3)",
        "",
        "Invented for the demo and the manual review, not real students. Generated by `scripts/readiness/demo_profiles.py`.",
        "",
        "| Profile | Track | CV | Assessment | Skill Coverage | Role Fit | General | Score | Top gap | Checks |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    all_ok = True
    for p in PROFILES:
        score, failures = check(engine, p)
        body = get_readiness(engine, build(p), lambda: None).body["data"]
        c = body["components"]
        gap = body["next_action"].get("skill_name", "maintain")
        ok = "pass" if not failures else "FAIL: " + "; ".join(failures)
        all_ok = all_ok and not failures
        lines.append(
            f"| {p.title} | {p.track} | {c['cv_score']} | {c['assessment_score']} | {c['skill_coverage']} | "
            f"{c['role_fit']} | {c['general_employability']} | **{score}** | {gap} | {ok} |"
        )
        print(f"{p.key} {p.track:13} score {score:3}  top gap: {gap:32} checks: {ok}")
    lines += [
        "",
        "Checks per profile: raising any one required skill by one level never lowers the score; a skill the "
        "track does not require changes nothing; without an assessment the student gets 409 NO_ASSESSMENT.",
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Report written to {REPORT.relative_to(ROOT)}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
