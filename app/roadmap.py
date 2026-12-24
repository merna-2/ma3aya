from datetime import date, datetime
from hashlib import sha256
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.auth import CurrentStudent, lock_student
from app.database import DB
from app.errors import APIError, errors
from app.gap import load_skill_data, prerequisite_edges, uses_current_catalog
from app.journey import require_profile
from app.models import Roadmap, RoadmapItem, RoadmapSnapshot, Skill, StudentSkill
from app.prerequisite_graph import CycleError
from app.roadmap_generator import RoadmapGenerator

router = APIRouter(prefix="/roadmaps", tags=["Roadmap"], responses=errors(401, 422))
StepStatus = Literal["not_started", "in_progress", "completed", "delayed"]
DelayReason = Literal["time", "difficulty", "lost_interest", "emergency", "other"]


class StepOut(BaseModel):
    id: int
    skill_id: str
    name: str
    position: int
    status: StepStatus
    priority: float
    required_level: int
    target_date: date
    prerequisite_ids: list[str]
    blocked_by: list[str]
    delay_reason: DelayReason | None


class RoadmapOut(BaseModel):
    id: int
    career_id: str | None
    total_steps: int
    completed_steps: int
    progress_percent: int
    focus_step: StepOut | None
    replan_available: bool
    steps: list[StepOut]


class ProgressInput(BaseModel):
    status: StepStatus
    delay_reason: DelayReason | None = None


class ReplanInput(BaseModel):
    delay_reason: DelayReason
    hours_per_week: int = Field(ge=1, le=60)
    deadline: date


class ReplanApply(ReplanInput):
    preview_id: str = Field(min_length=64, max_length=64)


class ProposedStep(BaseModel):
    skill_id: str
    required_level: int
    priority: float
    target_date: date


class ReplanPreview(BaseModel):
    preview_id: str
    steps: list[ProposedStep]
    steps_after_deadline: int


def today():
    return datetime.now(ZoneInfo("Africa/Cairo")).date()


def current_roadmap(db: DB, student_id: int):
    roadmap = db.scalar(select(Roadmap).where(Roadmap.student_id == student_id))
    if roadmap is None:
        raise APIError(404, "roadmap_not_found", "Create a roadmap first.")
    return roadmap


def roadmap_items(db: DB, roadmap_id: int):
    return list(db.scalars(select(RoadmapItem).where(RoadmapItem.roadmap_id == roadmap_id)
                           .order_by(RoadmapItem.position)))


def effective_status(item: RoadmapItem, day: date):
    if item.status in {"not_started", "in_progress"} and item.target_date < day:
        return "delayed"
    return item.status


def describe_roadmap(db: DB, roadmap: Roadmap):
    items = roadmap_items(db, roadmap.id)
    skills = {row.id: row.name for row in db.scalars(select(Skill))}
    learned = set(db.scalars(select(StudentSkill.skill_id).where(
        StudentSkill.student_id == roadmap.student_id, StudentSkill.level >= 1
    )))
    parents = {}
    for parent, skill_id in prerequisite_edges(db, not roadmap.uses_legacy_taxonomy):
        parents.setdefault(skill_id, set()).add(parent)

    day = today()
    steps = []
    for item in items:
        prerequisites = parents.get(item.skill_id, set())
        steps.append(StepOut(
            id=item.id, skill_id=item.skill_id, name=skills[item.skill_id], position=item.position,
            status=effective_status(item, day), required_level=item.required_level, priority=item.priority,
            target_date=item.target_date, prerequisite_ids=sorted(prerequisites),
            blocked_by=sorted(prerequisites - learned) if item.status != "completed" else [],
            delay_reason=item.delay_reason,
        ))
    completed = sum(step.status == "completed" for step in steps)
    ready = [step for step in steps if step.status != "completed" and not step.blocked_by]
    focus = next((step for step in ready if step.status == "in_progress"), ready[0] if ready else None)
    return RoadmapOut(
        id=roadmap.id, career_id=roadmap.career_id, total_steps=len(steps), completed_steps=completed,
        progress_percent=round(100 * completed / len(steps)) if steps else 100,
        focus_step=focus, replan_available=any(step.status == "delayed" for step in steps), steps=steps,
    )


def save_snapshot(db: DB, roadmap: Roadmap):
    view = describe_roadmap(db, roadmap)
    db.add(RoadmapSnapshot(roadmap_id=roadmap.id, items=[
        step.model_dump(mode="json") for step in view.steps
    ]))
    return view


def make_plan(db: DB, student_id, career_id, day, hours, deadline=None):
    data = load_skill_data(db, student_id, career_id)
    try:
        return RoadmapGenerator().generate(data, day, hours, deadline)
    except CycleError as exc:
        raise APIError(409, "taxonomy_cycle", str(exc)) from exc


def replace_open_items(db: DB, roadmap: Roadmap, plan, preserve_progress=True, delay_reason=None):
    existing = {item.skill_id: item for item in roadmap_items(db, roadmap.id)}
    planned = {step.skill_id for step in plan}
    kept = []
    for skill, item in list(existing.items()):
        if preserve_progress and item.status == "completed" and skill not in planned:
            kept.append(item)
        elif not preserve_progress or skill not in planned:
            db.delete(item)
            del existing[skill]
    db.flush()
    for position, item in enumerate(kept, start=1):
        item.position = position
    day = today()
    for position, step in enumerate(plan, start=len(kept) + 1):
        item = existing.get(step.skill_id)
        if item is None:
            item = RoadmapItem(roadmap_id=roadmap.id, skill_id=step.skill_id, status="not_started")
            db.add(item)
        elif effective_status(item, day) == "delayed" or item.status == "completed":
            item.status = "not_started"
            item.delay_reason = delay_reason
        item.position = position
        item.required_level = step.required_level
        item.priority = step.priority
        item.target_date = step.target_date
    db.flush()


@router.post("", responses=errors(409))
def create_roadmap(db: DB, student: CurrentStudent) -> RoadmapOut:
    """Generate a roadmap or return the existing one for the selected career."""
    lock_student(db, student)
    profile = require_profile(db, student.id)
    roadmap = db.scalar(select(Roadmap).where(Roadmap.student_id == student.id))
    if roadmap is not None and roadmap.career_id == profile.career_id:
        return describe_roadmap(db, roadmap)
    plan = make_plan(db, student.id, profile.career_id, today(), profile.hours_per_week)
    if roadmap is None:
        roadmap = Roadmap(student_id=student.id, career_id=profile.career_id)
        db.add(roadmap)
        db.flush()
    else:
        roadmap.career_id = profile.career_id
    roadmap.uses_legacy_taxonomy = not uses_current_catalog(db, profile.career_id)
    replace_open_items(db, roadmap, plan, preserve_progress=False)
    view = save_snapshot(db, roadmap)
    db.commit()
    return view


@router.get("/current", responses=errors(404))
def read_roadmap(db: DB, student: CurrentStudent) -> RoadmapOut:
    return describe_roadmap(db, current_roadmap(db, student.id))


@router.patch("/current/steps/{step_id}", responses=errors(404, 409))
def update_step(step_id: int, data: ProgressInput, db: DB, student: CurrentStudent) -> RoadmapOut:
    lock_student(db, student)
    roadmap = current_roadmap(db, student.id)
    item = db.get(RoadmapItem, step_id)
    if item is None or item.roadmap_id != roadmap.id:
        raise APIError(404, "step_not_found", "Roadmap step not found.")
    view = describe_roadmap(db, roadmap)
    step = next(step for step in view.steps if step.id == item.id)
    if item.status == "completed" and data.status != "completed":
        raise APIError(409, "step_completed", "Completed steps cannot be reopened.")
    if step.blocked_by and data.status in {"in_progress", "completed"}:
        raise APIError(409, "prerequisites_incomplete", "Learn the prerequisites first.", step.blocked_by)
    if data.status == "in_progress" and any(
        other.id != step_id and other.status == "in_progress" for other in view.steps
    ):
        raise APIError(409, "active_step_exists", "Finish or pause your active step first.")
    if data.delay_reason is not None and data.status != "delayed":
        raise APIError(422, "invalid_delay_reason", "A delay reason requires the delayed status.")
    if item.status == data.status and (data.delay_reason is None or item.delay_reason == data.delay_reason):
        return view
    item.status = data.status
    if data.delay_reason is not None:
        item.delay_reason = data.delay_reason
    if data.status == "completed":
        learned = db.get(StudentSkill, (student.id, item.skill_id))
        if learned is None:
            db.add(StudentSkill(
                student_id=student.id, skill_id=item.skill_id, level=item.required_level,
                roadmap_level=item.required_level,
            ))
        else:
            learned.roadmap_level = max(learned.roadmap_level, item.required_level)
            learned.level = max(learned.assessment_level, learned.roadmap_level)
    db.flush()
    result = save_snapshot(db, roadmap)
    db.commit()
    return result


def preview_replan(db: DB, student_id: int, data: ReplanInput, roadmap: Roadmap):
    profile = require_profile(db, student_id)
    if profile.career_id != roadmap.career_id:
        raise APIError(409, "career_changed", "Generate a roadmap for your new career first.")
    current = describe_roadmap(db, roadmap)
    if not current.replan_available:
        raise APIError(409, "roadmap_on_track", "Replanning starts when a step is delayed.")
    day = today()
    if data.deadline <= day:
        raise APIError(422, "invalid_deadline", "Choose a future deadline.")
    plan = make_plan(db, student_id, roadmap.career_id, day, data.hours_per_week, data.deadline)
    proposed = [ProposedStep.model_validate(step, from_attributes=True) for step in plan]
    fingerprint = current.model_dump_json() + data.model_dump_json() + "".join(
        step.model_dump_json() for step in proposed
    )
    return plan, ReplanPreview(
        preview_id=sha256(fingerprint.encode()).hexdigest(), steps=proposed,
        steps_after_deadline=sum(step.target_date > data.deadline for step in proposed),
    )


@router.post("/current/replan/preview", responses=errors(404, 409))
def preview(data: ReplanInput, db: DB, student: CurrentStudent) -> ReplanPreview:
    lock_student(db, student)
    roadmap = current_roadmap(db, student.id)
    _plan, result = preview_replan(db, student.id, data, roadmap)
    return result


@router.post("/current/replan/apply", responses=errors(404, 409))
def apply(data: ReplanApply, db: DB, student: CurrentStudent) -> RoadmapOut:
    lock_student(db, student)
    roadmap = current_roadmap(db, student.id)
    inputs = ReplanInput.model_validate(data.model_dump(exclude={"preview_id"}))
    plan, result = preview_replan(db, student.id, inputs, roadmap)
    if result.preview_id != data.preview_id:
        raise APIError(409, "stale_preview", "Generate a fresh preview before applying.")
    profile = require_profile(db, student.id)
    profile.hours_per_week = data.hours_per_week
    roadmap.uses_legacy_taxonomy = not uses_current_catalog(db, roadmap.career_id)
    replace_open_items(db, roadmap, plan, delay_reason=data.delay_reason)
    view = save_snapshot(db, roadmap)
    db.commit()
    return view
