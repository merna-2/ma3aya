from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessment import FOUNDATIONS
from app.auth import CurrentStudent
from app.database import DB
from app.errors import errors
from app.journey import require_profile
from app.models import Career, CareerRequiredSkill, CareerSkillDemand, Skill, SkillPrerequisite, StudentSkill

router = APIRouter(tags=["Skill Gap"], responses=errors(401, 409))


class GapItem(BaseModel):
    skill_id: str
    name: str
    current_level: int
    required_level: int
    gap: float
    market_demand: float | None
    dependency_importance: float
    priority: float
    status: Literal["missing", "partial", "met"]
    requirement_type: str | None = None
    alternative_group: str | None = None
    alternative_skill_ids: list[str] = Field(default_factory=list)


class SkillGapOut(BaseModel):
    career_id: str | None
    mode: Literal["career", "exploration"]
    demand_source: str | None = None
    items: list[GapItem]
    next_action: str


@dataclass
class RequirementInfo:
    kind: str | None
    group: str | None


@dataclass
class SkillData:
    skills: dict[str, Skill]
    levels: dict[str, int]
    demands: dict[str, tuple[int, float | None]]
    edges: list[tuple[str, str]]
    dependency_counts: Counter
    requirements: dict[str, RequirementInfo] = field(default_factory=dict)
    demand_source: str | None = None

    def item(self, skill_id: str, required_level: int, demand: float | None) -> GapItem:
        current = self.levels.get(skill_id, 0)
        gap = max(0, required_level - current) / required_level
        importance = self.dependency_counts[skill_id] / max(self.dependency_counts.values(), default=1)
        return GapItem(
            skill_id=skill_id, name=self.skills[skill_id].name, current_level=current,
            required_level=required_level, gap=round(gap, 4), market_demand=demand,
            dependency_importance=round(importance, 4),
            priority=round(0.45 * gap + 0.35 * (demand or 0) + 0.20 * importance, 4) if gap else 0,
            status="met" if not gap else "partial" if current else "missing",
        )

    def requirements_for_student(self):
        selected = {}
        groups = {}
        for skill_id, target in self.demands.items():
            info = self.requirements.get(skill_id)
            if info and info.group:
                groups.setdefault(info.group, []).append(skill_id)
            else:
                selected[skill_id] = target
        for members in groups.values():
            # First use a skill already meeting the target; otherwise favor evidence
            # already earned, with CSV order breaking ties.
            chosen = max(members, key=lambda skill_id: min(self.levels.get(skill_id, 0), self.demands[skill_id][0]))
            selected[chosen] = self.demands[chosen]
        return {skill_id: self.demands[skill_id] for skill_id in self.demands if skill_id in selected}


def uses_current_catalog(db: Session, career_id: str | None):
    return career_id is None or db.get(Career, career_id).is_active


def prerequisite_edges(db: Session, current: bool | None):
    query = select(SkillPrerequisite.prerequisite_id, SkillPrerequisite.skill_id)
    if current is not None:
        query = query.where(SkillPrerequisite.current_catalog if current else SkillPrerequisite.legacy_catalog)
    return [tuple(row) for row in db.execute(query)]


def load_skill_data(db: Session, student_id: int, career_id: str | None, updated_catalog: bool = True):
    skills = {skill.id: skill for skill in db.scalars(select(Skill))}
    levels = dict(db.execute(
        select(StudentSkill.skill_id, StudentSkill.level).where(StudentSkill.student_id == student_id)
    ).tuples().all())
    current = uses_current_catalog(db, career_id) if updated_catalog else None
    edges = prerequisite_edges(db, current)
    requirements = {}
    source = None
    if career_id is None:
        if current:
            core = db.scalars(select(Skill.id).where(Skill.is_current, Skill.is_core).order_by(Skill.id))
            demands = {skill_id: (1, None) for skill_id in core}
        else:
            demands = {skill_id: (level, None) for skill_id, level in FOUNDATIONS.items()}
    else:
        required = select(CareerRequiredSkill).where(CareerRequiredSkill.career_id == career_id)
        if current:
            market = {
                row.skill_id: row for row in db.scalars(
                    select(CareerSkillDemand).where(CareerSkillDemand.career_id == career_id)
                ) if row.demand_score is not None
            }
            query = required.where(CareerRequiredSkill.catalog_position.is_not(None)).order_by(
                CareerRequiredSkill.catalog_position
            )
            demands = {}
            for row in db.scalars(query):
                requirements[row.skill_id] = RequirementInfo(row.requirement_type, row.alternative_group)
                demand = market.get(row.skill_id)
                demands[row.skill_id] = (row.required_level, demand.demand_score if demand else None)
            sources = {row.source for row in market.values()}
            source = next(iter(sources)) if len(sources) == 1 else "mixed" if sources else None
        else:
            demands = {
                row.skill_id: (row.required_level, row.market_demand)
                for row in db.scalars(required)
            }
            source = "academic_demo_seed"
    return SkillData(skills, levels, demands, edges, Counter(parent for parent, _child in edges), requirements, source)


@router.get("/skill-gap")
def skill_gap(request: Request, db: DB, student: CurrentStudent) -> SkillGapOut:
    profile = require_profile(db, student.id)
    data = load_skill_data(db, student.id, profile.career_id, request.app.state.settings.release >= 3)
    items = []
    for skill_id, requirement in data.requirements_for_student().items():
        item = data.item(skill_id, *requirement)
        info = data.requirements.get(skill_id)
        if info:
            item.requirement_type = info.kind
            item.alternative_group = info.group
            if info.group:
                item.alternative_skill_ids = [key for key, candidate in data.requirements.items()
                                              if candidate.group == info.group and key != skill_id]
        items.append(item)
    items.sort(key=lambda item: -item.priority)
    if profile.career_id is None:
        action = "Explore a career and try a foundation skill."
    elif items and items[0].status != "met":
        action = f"Start with a roadmap step toward {items[0].name}."
    else:
        action = "Practice your skills in a small project."
    return SkillGapOut(career_id=profile.career_id, mode="exploration" if profile.career_id is None else "career",
                       items=items, next_action=action, demand_source=data.demand_source)
