"""Data contracts for the AI mentor (M6), following the Ma3aya spec section 5.

  - StudentData : stored facts about the student (the source of truth)
  - LLMReply    : the fixed JSON contract the LLM must return
                  {intent, context_used, recommendation, reason,
                   next_actions, requires_confirmation}
  - MentorReply : what the API/frontend receives (LLMReply + facts from the server)

Design rules:
  * The LLM never repeats facts we already know (score, next step). The server
    attaches them from stored data, so they can never be wrong.
  * Cold start: the Employability Score is hidden until a real CV was analyzed
    (`StudentData.shown_score`), and it never appears without the approved fairness
    statement (`StudentData.fairness_statement`, already in the reply language).
  * This phase the Mentor only answers: requires_confirmation is always False
    unless the engine is explicitly built with allow_confirmation=True.
  * Sequence 7 / Activity 5: every reply carries the disclaimer ("guidance, not a
    guarantee"), a messageId and (only when a change is proposed) a proposalId.
  * Sequence 7 step 4: the Mentor reads profile (tone), skills, gap, roadmap and last
    readiness. Roadmap state is `StudentData.roadmap` (RoadmapItem per skill/step).
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

Tone = Literal["Friendly", "Direct", "Motivational"]
Market = Literal["local", "international", "both"]
Language = Literal["en", "ar"]
StepStatus = Literal["NOT_STARTED", "IN_PROGRESS", "COMPLETED", "DELAYED"]  # spec 4.5


def _strip_nonempty(v, what):
    v = v.strip()
    if not v:
        raise ValueError(f"{what} is empty")
    return v


class RoadmapItem(BaseModel):
    """One roadmap step as the Mentor sees it (read-only copy of stored data)."""

    skill: str
    status: StepStatus = "NOT_STARTED"
    target_date: Optional[str] = None  # ISO date, as stored

    @field_validator("skill")
    @classmethod
    def skill_ok(cls, v):
        return _strip_nonempty(v, "roadmap skill")


class StudentData(BaseModel):
    skills: list[str] = Field(default_factory=list)  # skills the student has
    gaps: list[str] = Field(default_factory=list)  # missing skills, by priority
    roadmap: list[RoadmapItem] = Field(default_factory=list)  # current roadmap, in order
    readiness_score: Optional[float] = Field(default=None, ge=0, le=100)
    # In the reply language, from the readiness messages catalog (core.readiness_texts).
    next_step: Optional[str] = None
    fairness_statement: Optional[str] = None  # approved Bias & Fairness text for the score
    track: Optional[str] = None  # None = "Not sure yet / Help me explore"
    tone: Tone = "Friendly"
    market: Optional[Market] = None
    cv_analyzed: bool = False  # a real CV has been analyzed (cold-start rule)

    @field_validator("skills", "gaps")
    @classmethod
    def clean_skill_names(cls, values):
        cleaned = [v.strip() for v in values]
        if any(not v for v in cleaned):
            raise ValueError("skill names must not be empty")
        return cleaned

    @property
    def roadmap_skills(self) -> list[str]:
        return [step.skill for step in self.roadmap]

    @property
    def delayed_skills(self) -> list[str]:
        return [step.skill for step in self.roadmap if step.status == "DELAYED"]

    @property
    def shown_score(self) -> Optional[float]:
        """The only score that may ever be shown or compared against: after a real CV
        was analyzed, and only together with its approved fairness statement."""
        if not self.cv_analyzed or not (self.fairness_statement or "").strip():
            return None
        return self.readiness_score


class LLMReply(BaseModel):
    """Shape of the JSON the LLM must return. All six keys are required;
    extra fields are ignored."""

    intent: str
    context_used: list[str]
    recommendation: str
    reason: str
    next_actions: list[str]
    requires_confirmation: bool

    @field_validator("intent")
    @classmethod
    def intent_ok(cls, v):
        return _strip_nonempty(v, "intent")[:80]

    @field_validator("recommendation")
    @classmethod
    def recommendation_ok(cls, v):
        return _strip_nonempty(v, "recommendation")

    @field_validator("reason")
    @classmethod
    def reason_ok(cls, v):
        return _strip_nonempty(v, "reason")

    @field_validator("context_used", "next_actions")
    @classmethod
    def items_ok(cls, values):
        return [_strip_nonempty(v, "list item") for v in values]


class Card(BaseModel):
    title: str
    text: str


class MentorReply(BaseModel):
    """Shape returned to the frontend (Sequence 7, step 32)."""

    message_id: Optional[str] = None  # set per answer by the engine, never cached
    proposal_id: Optional[str] = None  # only when requires_confirmation (not this phase)
    intent: str
    context_used: list[str] = Field(default_factory=list)
    recommendation: str
    reason: str
    next_actions: list[str] = Field(default_factory=list)
    requires_confirmation: bool = False
    # Facts attached from stored data, never taken from the LLM.
    readiness_score: Optional[float] = None
    next_step: Optional[str] = None
    fairness_statement: Optional[str] = None  # always present when a score is
    disclaimer: str = ""  # "guidance, not a guarantee" - always present (Activity 5)
    cards: list[Card] = Field(default_factory=list)  # deterministic, fallback only
    # True when the answer rests on at least one sourced knowledge entry. False means
    # general guidance only: the frontend should label it so (e.g. "General advice").
    grounded: bool = False
    language: Language = "en"
    source: Literal["llm", "fallback"]
    # Only set when source == "fallback"; lets us measure why it happened.
    fallback_reason: Optional[Literal["llm_unavailable", "invalid_reply"]] = None

    @model_validator(mode="after")
    def consistent(self):
        if self.source == "llm" and self.fallback_reason is not None:
            raise ValueError("fallback_reason must be empty when source is 'llm'")
        if self.source == "fallback":
            if self.fallback_reason is None:
                raise ValueError("fallback_reason is required when source is 'fallback'")
            if self.requires_confirmation:
                raise ValueError("a fallback reply never requires confirmation")
        if self.readiness_score is not None and not self.fairness_statement:
            raise ValueError("a score is never returned without the fairness statement")
        if not self.disclaimer.strip():
            raise ValueError("every reply carries the disclaimer (guidance, not a guarantee)")
        if self.proposal_id is not None and not self.requires_confirmation:
            raise ValueError("a proposal_id only exists when the reply requires confirmation")
        return self
