from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.auth import CurrentStudent, lock_student
from app.database import DB
from app.errors import APIError, errors
from app.models import Career, Skill, SkillAlias, StudentProfile

router = APIRouter(responses=errors(401, 422))


class OnboardingInput(BaseModel):
    career_id: str | None = Field(default=None, max_length=50, description="Null means help me explore.")
    academic_year: Literal["first", "second", "third", "fourth", "fifth_or_more", "graduate", "other"]
    background: Literal["beginner", "coursework", "projects", "work_experience"]
    goal: str = Field(min_length=1, max_length=300)
    market: Literal["local", "international", "both", "undecided"] = "undecided"
    mentor_tone: Literal["friendly", "direct", "motivational"] = "friendly"
    has_cv: bool = False
    hours_per_week: int = Field(default=5, ge=1, le=60)
    language: Literal["ar", "en"] = "ar"


class OnboardingOut(OnboardingInput):
    model_config = ConfigDict(from_attributes=True)

    next_action: Literal["diagnostic_assessment", "specialization_discovery"]


class CareerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str


class CareersOut(BaseModel):
    items: list[CareerOut]
    exploration_available: bool = True


class SkillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str


def require_profile(db: DB, student_id: int) -> StudentProfile:
    profile = db.get(StudentProfile, student_id)
    if profile is None:
        raise APIError(409, "onboarding_required", "Complete onboarding to continue.")
    return profile


def profile_response(profile: StudentProfile):
    action = "specialization_discovery" if profile.career_id is None else "diagnostic_assessment"
    return OnboardingOut(**OnboardingInput.model_validate(profile, from_attributes=True).model_dump(),
                         next_action=action)


@router.get("/careers", tags=["Catalog"])
def list_careers(db: DB, _student: CurrentStudent) -> CareersOut:
    careers = db.scalars(select(Career).order_by(Career.name))
    return CareersOut(items=[CareerOut.model_validate(career) for career in careers])


@router.get("/skills", tags=["Catalog"])
def list_skills(db: DB, _student: CurrentStudent) -> list[SkillOut]:
    return [SkillOut.model_validate(skill) for skill in db.scalars(select(Skill).order_by(Skill.name))]


@router.get("/skills/resolve", tags=["Catalog"], responses=errors(404))
def resolve_skill(name: str, db: DB, _student: CurrentStudent) -> SkillOut:
    key = name.strip().casefold()
    skill = db.get(Skill, key)
    if skill is None:
        alias = db.get(SkillAlias, key)
        skill = db.get(Skill, alias.skill_id) if alias else None
    if skill is None:
        raise APIError(404, "skill_not_found", "No canonical skill matches this name.")
    return SkillOut.model_validate(skill)


@router.get("/onboarding", tags=["Onboarding"], responses=errors(409))
def read_onboarding(db: DB, student: CurrentStudent) -> OnboardingOut:
    return profile_response(require_profile(db, student.id))


@router.put("/onboarding", tags=["Onboarding"], responses=errors(404))
def update_onboarding(data: OnboardingInput, db: DB, student: CurrentStudent) -> OnboardingOut:
    lock_student(db, student)
    if data.career_id is not None and db.get(Career, data.career_id) is None:
        raise APIError(404, "career_not_found", "Choose a career from the catalog.")
    values = data.model_dump()
    values["goal"] = data.goal.strip()
    if not values["goal"]:
        raise APIError(422, "invalid_goal", "Goal cannot be blank.")
    profile = db.get(StudentProfile, student.id)
    if profile is None:
        profile = StudentProfile(student_id=student.id, **values)
        db.add(profile)
    else:
        for field, value in values.items():
            setattr(profile, field, value)
    db.commit()
    return profile_response(profile)
