"""AI Mentor endpoint (M6). The mentor only answers: it never changes the student's data."""

import logging
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.auth import CurrentStudent
from app.database import DB
from app.errors import APIError, errors
from app.gap import skill_gap
from app.journey import require_profile
from app.mentor_kb import DatabaseRetriever
from app.models import Assessment, Career, Conversation, Message, Roadmap, Skill, StudentSkill, utcnow
from app.readiness import ENGINE as READINESS_ENGINE
from app.readiness import build_input, latest_valid_attempt
from app.readiness_engine import get_readiness
from app.roadmap import describe_roadmap
from core import readiness_texts
from core.language import detect_language
from core.mentor_engine import MAX_QUESTION_CHARS, MentorEngine
from core.schemas import Card, RoadmapItem, StudentData

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/mentor", tags=["Mentor"], responses=errors(401, 422))
# Arabic is the noun ("learning X"), not an imperative: the readiness catalog's neutral form.
NEXT_STEP = {"en": "Learn {skill}", "ar": "تعلُّم {skill}"}
MAX_CONVERSATIONS = 50
TITLE_CHARS = 80


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS, examples=["إزاي أبدأ أتعلم SQL؟"])
    conversation_id: int | None = Field(default=None, description="Null starts a new conversation.")


class ChatOut(BaseModel):
    conversation_id: int
    message_id: int
    intent: str
    recommendation: str
    reason: str
    next_actions: list[str]
    context_used: list[str] = Field(description="Student data fields and knowledge entry ids behind the answer.")
    grounded: bool = Field(description="False means general advice, not based on a knowledge entry.")
    requires_confirmation: bool
    readiness_score: float | None = Field(description="Null until a CV has been analyzed.")
    fairness_statement: str | None = Field(description="Show it whenever a score is shown.")
    next_step: str | None
    cards: list[Card] = Field(description="Only filled when source is fallback.")
    disclaimer: str
    language: Literal["ar", "en"]
    source: Literal["llm", "fallback"]


class ConversationOut(BaseModel):
    id: int
    title: str = Field(description="The start of the student's first message.")
    created_at: datetime


class MessageOut(BaseModel):
    id: int
    sender: Literal["student", "mentor"]
    content: str
    sent_at: datetime
    reply: ChatOut | None = Field(description="The mentor's full answer as /mentor/chat returned it; null for the student.")


class ExplanationOut(BaseModel):
    message_id: int
    reason: str


def own_conversation(db, student_id, conversation_id) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.student_id != student_id:
        raise APIError(404, "conversation_not_found", "Conversation not found.")
    return conversation


def build_engine(session_factory):
    readiness_texts.load_catalog()  # fail at startup, not on a student's question
    return MentorEngine(retriever=DatabaseRetriever(session_factory))


def current_readiness(db: DB, student_id: int, career: Career | None) -> dict | None:
    """The readiness response data for the student's track, computed exactly as
    GET /readiness does, or None when there is no score (no track, no assessment,
    no analyzed CV...) or it cannot be computed now. A readiness problem never takes
    the rest of the mentor's data down: the reply is then given without a score."""
    if career is None:
        return None
    try:
        attempt, _legacy = latest_valid_attempt(db, student_id, career.id)
        engine_input = build_input(db, student_id, career.id, career, attempt)
        outcome = get_readiness(READINESS_ENGINE, engine_input, load_previous=lambda: None)
    except Exception:
        logger.exception("Readiness could not be computed for the mentor")
        return None
    return outcome.body["data"] if outcome.http_status == 200 else None


def load_student_data(request: Request, db: DB, student: CurrentStudent, profile, language) -> StudentData:
    """What the mentor may know about the student, read from the database on every message."""
    skills = list(db.scalars(
        select(Skill.name).join(StudentSkill, StudentSkill.skill_id == Skill.id)
        .where(StudentSkill.student_id == student.id, StudentSkill.level > 0).order_by(Skill.name)
    ))
    assessed = db.scalar(select(Assessment.id).where(
        Assessment.student_id == student.id, Assessment.submitted_at.is_not(None)
    ).limit(1))
    gaps = []
    # Before any evidence every skill looks missing, and that is not a fact about the student.
    if skills or assessed is not None:
        gaps = [item.name for item in skill_gap(request, db, student).items if item.status != "met"]

    steps, next_step = [], None
    roadmap = db.scalar(select(Roadmap).where(Roadmap.student_id == student.id))
    # After a career change the old roadmap stays until the student generates a new one.
    if roadmap is not None and roadmap.career_id == profile.career_id:
        view = describe_roadmap(db, roadmap)
        steps = [RoadmapItem(skill=step.name, status=step.status.upper(), target_date=step.target_date.isoformat())
                 for step in view.steps]
        if view.focus_step:
            next_step = NEXT_STEP[language].format(skill=view.focus_step.name)

    career = db.get(Career, profile.career_id) if profile.career_id else None
    score, fairness = None, None
    readiness = current_readiness(db, student.id, career)
    if readiness is not None:
        # The readiness engine only scores after a CV was analyzed (precondition NO_CV_SCORE),
        # so a readiness response is also the cold-start signal.
        score = readiness["employability_score"]["value"]
        fairness = readiness_texts.fairness_statement(readiness, language)
        # The readiness next action replaces the roadmap step, in the reply language.
        next_step = readiness_texts.next_step(readiness, language) or next_step
    # OPEN DECISION (owner): without a readiness response (cold start), next_step stays the
    # roadmap's focus step, as before. Change here if the owner decides otherwise.
    return StudentData(
        skills=skills, gaps=gaps, roadmap=steps, next_step=next_step,
        track=career.name if career else None, tone=profile.mentor_tone.capitalize(),
        market=None if profile.market == "undecided" else profile.market,
        readiness_score=score, cv_analyzed=readiness is not None, fairness_statement=fairness,
    )


@router.post("/chat", responses=errors(404, 409))
def chat(data: ChatInput, request: Request, db: DB, student: CurrentStudent) -> ChatOut:
    """Answer one message and save both sides of the exchange."""
    received_at = utcnow()
    question = data.message.strip()
    if not question:
        raise APIError(422, "invalid_message", "Message cannot be blank.")
    conversation = None
    if data.conversation_id is not None:
        conversation = own_conversation(db, student.id, data.conversation_id)
    profile = require_profile(db, student.id)
    try:
        student_data = load_student_data(
            request, db, student, profile, detect_language(question, profile.language)
        )
    except Exception:
        # UC-33 E1: the mentor says it cannot see the data now and gives general guidance only.
        logger.exception("Student data could not be read for the mentor")
        db.rollback()
        student_data = None
    # The answer can take several seconds: give the connection back to the pool meanwhile.
    db.commit()
    reply = request.app.state.mentor_engine.answer(question, student_data, ui_language=profile.language)

    if conversation is None:
        conversation = Conversation(student_id=student.id)
        db.add(conversation)
        db.flush()
    db.add(Message(conversation_id=conversation.id, sender="student", content=question, sent_at=received_at))
    db.flush()
    # message_id and proposal_id are the engine's own; the saved row's id is the real one.
    body = reply.model_dump(mode="json", exclude={"message_id", "proposal_id"})
    answer = Message(conversation_id=conversation.id, sender="mentor", content=reply.recommendation, reply=body)
    db.add(answer)
    db.commit()
    return ChatOut(conversation_id=conversation.id, message_id=answer.id, **body)


@router.get("/conversations")
def conversations(db: DB, student: CurrentStudent) -> list[ConversationOut]:
    """The student's latest conversations, newest first."""
    first_message = (
        select(func.min(Message.id)).where(Message.conversation_id == Conversation.id)
        .correlate(Conversation).scalar_subquery()
    )
    rows = db.execute(
        select(Conversation.id, Conversation.created_at, Message.content)
        .join(Message, Message.id == first_message)
        .where(Conversation.student_id == student.id)
        .order_by(Conversation.id.desc()).limit(MAX_CONVERSATIONS)
    )
    return [ConversationOut(id=row.id, title=row.content[:TITLE_CHARS], created_at=row.created_at) for row in rows]


@router.get("/conversations/{conversation_id}/messages", responses=errors(404))
def conversation_messages(conversation_id: int, db: DB, student: CurrentStudent) -> list[MessageOut]:
    """Every message of one conversation, oldest first."""
    conversation = own_conversation(db, student.id, conversation_id)
    rows = db.scalars(select(Message).where(Message.conversation_id == conversation.id).order_by(Message.id))
    return [
        MessageOut(
            id=row.id, sender=row.sender, content=row.content, sent_at=row.sent_at,
            reply=ChatOut(conversation_id=conversation.id, message_id=row.id, **row.reply) if row.reply else None,
        )
        for row in rows
    ]


@router.get("/explanation", responses=errors(404))
def explanation(
    db: DB, student: CurrentStudent, message_id: Annotated[int, Query(alias="messageId")]
) -> ExplanationOut:
    """Why the mentor gave this answer (the reason stored with the message)."""
    message = db.scalar(
        select(Message).join(Conversation, Conversation.id == Message.conversation_id)
        .where(Message.id == message_id, Message.sender == "mentor", Conversation.student_id == student.id)
    )
    if message is None:
        raise APIError(404, "message_not_found", "Message not found.")
    return ExplanationOut(message_id=message.id, reason=message.reply["reason"])
