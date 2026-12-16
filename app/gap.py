from collections import Counter
from dataclasses import dataclass
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessment import FOUNDATIONS
from app.auth import CurrentStudent
from app.database import DB
from app.errors import errors
from app.journey import require_profile
from app.models import CareerRequiredSkill, Skill, SkillPrerequisite, StudentSkill

router = APIRouter(tags=["Skill Gap"], responses=errors(401, 409))


class GapItem(BaseModel):
    skill_id: str
    name: str
    current_level: int
    required_level: int
    gap: float
    market_demand: float
    dependency_importance: float
    priority: float
    status: Literal["missing", "partial", "met"]


class SkillGapOut(BaseModel):
    career_id: str | None
    mode: Literal["career", "exploration"]
    demand_source: Literal["academic_demo_seed"] = "academic_demo_seed"
    items: list[GapItem]
    next_action: str


@dataclass
class SkillData:
    skills: dict[str, Skill]
    levels: dict[str, int]
    demands: dict[str, tuple[int, float]]
    edges: list[tuple[str, str]]
    dependency_counts: Counter

    def item(self, skill_id: str, required_level: int, demand: float) -> GapItem:
        current = self.levels.get(skill_id, 0)
        gap = max(0, required_level - current) / required_level
        importance = self.dependency_counts[skill_id] / max(self.dependency_counts.values(), default=1)
        return GapItem(
            skill_id=skill_id, name=self.skills[skill_id].name, current_level=current,
            required_level=required_level, gap=round(gap, 4), market_demand=demand,
            dependency_importance=round(importance, 4),
            priority=round(0.45 * gap + 0.35 * demand + 0.20 * importance, 4) if gap else 0,
            status="met" if not gap else "partial" if current else "missing",
        )


def load_skill_data(db: Session, student_id: int, career_id: str | None):
    skills = {skill.id: skill for skill in db.scalars(select(Skill))}
    levels = dict(db.execute(
        select(StudentSkill.skill_id, StudentSkill.level).where(StudentSkill.student_id == student_id)
    ).tuples().all())
    edges = [tuple(row) for row in db.execute(select(
        SkillPrerequisite.prerequisite_id, SkillPrerequisite.skill_id
    ))]
    if career_id is None:
        demands = {skill_id: (level, 0.0) for skill_id, level in FOUNDATIONS.items()}
    else:
        demands = {
            row.skill_id: (row.required_level, row.market_demand)
            for row in db.scalars(select(CareerRequiredSkill).where(CareerRequiredSkill.career_id == career_id))
        }
    return SkillData(skills, levels, demands, edges, Counter(parent for parent, _child in edges))


@router.get("/skill-gap")
def skill_gap(db: DB, student: CurrentStudent) -> SkillGapOut:
    profile = require_profile(db, student.id)
    data = load_skill_data(db, student.id, profile.career_id)
    items = sorted((data.item(skill_id, *req) for skill_id, req in data.demands.items()),
                   key=lambda item: (-item.priority, item.skill_id))
    if profile.career_id is None:
        action = "Explore a career and try a foundation skill."
    elif items and items[0].status != "met":
        action = f"Start with a roadmap step toward {items[0].name}."
    else:
        action = "Practice your skills in a small project."
    return SkillGapOut(career_id=profile.career_id, mode="exploration" if profile.career_id is None else "career",
                       items=items, next_action=action)
