from datetime import date, datetime, timezone

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, LargeBinary, String, Text, UniqueConstraint, false, true
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    refresh_id: Mapped[str] = mapped_column(String(36))


class Career(Base):
    __tablename__ = "careers"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text, deferred=True)
    is_active: Mapped[bool] = mapped_column(server_default=true(), deferred=True)


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), primary_key=True)
    career_id: Mapped[str | None] = mapped_column(ForeignKey("careers.id"))
    academic_year: Mapped[str] = mapped_column(String(20))
    background: Mapped[str] = mapped_column(String(30))
    goal: Mapped[str] = mapped_column(String(300))
    market: Mapped[str] = mapped_column(String(20))
    mentor_tone: Mapped[str] = mapped_column(String(20))
    has_cv: Mapped[bool]
    hours_per_week: Mapped[int]
    language: Mapped[str] = mapped_column(String(2))


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    estimated_hours: Mapped[int] = mapped_column(default=4)
    category: Mapped[str | None] = mapped_column(String(100), deferred=True)
    description: Mapped[str | None] = mapped_column(Text, deferred=True)
    difficulty_level: Mapped[int | None] = mapped_column(deferred=True)
    is_core: Mapped[bool] = mapped_column(server_default=false(), deferred=True)
    is_current: Mapped[bool] = mapped_column(server_default=false(), deferred=True)
    __table_args__ = (CheckConstraint("estimated_hours > 0", name="ck_skills_estimated_hours"),)


class SkillAlias(Base):
    __tablename__ = "skill_aliases"

    alias: Mapped[str] = mapped_column(String(100), primary_key=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"))


class SkillPrerequisite(Base):
    __tablename__ = "skill_prerequisites"

    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    prerequisite_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    legacy_catalog: Mapped[bool] = mapped_column(server_default=true(), deferred=True)
    current_catalog: Mapped[bool] = mapped_column(server_default=false(), deferred=True)
    __table_args__ = (CheckConstraint("skill_id <> prerequisite_id", name="ck_skill_prerequisites_self"),)


class CareerRequiredSkill(Base):
    __tablename__ = "career_required_skills"

    career_id: Mapped[str] = mapped_column(ForeignKey("careers.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    required_level: Mapped[int]
    market_demand: Mapped[float | None]
    requirement_type: Mapped[str | None] = mapped_column(String(16), deferred=True)
    alternative_group: Mapped[str | None] = mapped_column(String(64), deferred=True)
    catalog_position: Mapped[int | None] = mapped_column(deferred=True)
    __table_args__ = (
        CheckConstraint("required_level BETWEEN 1 AND 3", name="ck_career_required_skills_level"),
        CheckConstraint("market_demand BETWEEN 0 AND 1", name="ck_career_required_skills_demand"),
    )


class CareerSkillDemand(Base):
    __tablename__ = "career_skill_demand"

    career_id: Mapped[str] = mapped_column(ForeignKey("careers.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    demand_score: Mapped[float | None]
    source: Mapped[str] = mapped_column(String(100))
    __table_args__ = (CheckConstraint("demand_score BETWEEN 0 AND 1", name="ck_career_skill_demand_score"),)


class StudentSkill(Base):
    __tablename__ = "student_skills"

    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    level: Mapped[int]
    assessment_level: Mapped[int] = mapped_column(default=0)
    roadmap_level: Mapped[int] = mapped_column(default=0)
    __table_args__ = (
        CheckConstraint("level BETWEEN 0 AND 3", name="ck_student_skills_level"),
        CheckConstraint("assessment_level BETWEEN 0 AND 3", name="ck_student_skills_assessment"),
        CheckConstraint("roadmap_level BETWEEN 0 AND 3", name="ck_student_skills_roadmap"),
    )


class Question(Base):
    __tablename__ = "question_bank"

    id: Mapped[str] = mapped_column(String(70), primary_key=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), index=True)
    level: Mapped[int]
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str]] = mapped_column(JSON)
    correct_index: Mapped[int]
    career_id: Mapped[str | None] = mapped_column(ForeignKey("careers.id"), deferred=True)
    difficulty: Mapped[str | None] = mapped_column(String(10), deferred=True)
    catalog_position: Mapped[int | None] = mapped_column(deferred=True)
    explanation: Mapped[str | None] = mapped_column(Text, deferred=True)


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    career_id: Mapped[str | None] = mapped_column(ForeignKey("careers.id"))
    question_ids: Mapped[list[str]] = mapped_column(JSON)
    skill_levels: Mapped[dict[str, int] | None] = mapped_column(JSON)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AssessmentQuestionResult(Base):
    __tablename__ = "assessment_question_results"

    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), primary_key=True
    )
    question_id: Mapped[str] = mapped_column(String(70), primary_key=True)
    question_level: Mapped[int]
    is_correct: Mapped[bool]


class Roadmap(Base):
    __tablename__ = "roadmaps"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    career_id: Mapped[str | None] = mapped_column(ForeignKey("careers.id"))
    uses_legacy_taxonomy: Mapped[bool] = mapped_column(server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (UniqueConstraint("student_id", name="uq_roadmaps_student_id"),)


class RoadmapItem(Base):
    __tablename__ = "roadmap_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    roadmap_id: Mapped[int] = mapped_column(ForeignKey("roadmaps.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id"))
    position: Mapped[int]
    status: Mapped[str] = mapped_column(String(20))
    required_level: Mapped[int]
    priority: Mapped[float]
    target_date: Mapped[date]
    delay_reason: Mapped[str | None] = mapped_column(String(30))
    __table_args__ = (
        UniqueConstraint("roadmap_id", "skill_id", name="uq_roadmap_items_skill"),
        CheckConstraint(
            "status IN ('not_started', 'in_progress', 'completed', 'delayed')",
            name="ck_roadmap_items_status",
        ),
    )


class RoadmapSnapshot(Base):
    __tablename__ = "roadmap_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    roadmap_id: Mapped[int] = mapped_column(ForeignKey("roadmaps.id", ondelete="CASCADE"), index=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    items: Mapped[list[dict]] = mapped_column(JSON)


class CvAnalysis(Base):
    """One uploaded CV and its analysis (Nayera, S3). The file itself is never stored:
    only the analysis result, without the CV text (privacy)."""

    __tablename__ = "cv_analyses"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[str] = mapped_column(String(36), unique=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(10))
    size_bytes: Mapped[int]
    status: Mapped[str] = mapped_column(String(12))
    step: Mapped[str | None] = mapped_column(String(30))
    evaluation: Mapped[str | None] = mapped_column(String(10))
    # NULL unless every criterion was evaluated (partial evaluation, N1): readiness skips those rows.
    overall_score: Mapped[int | None]
    result: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[dict | None] = mapped_column(JSON)
    analyzer_version: Mapped[str | None] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("status IN ('PROCESSING', 'DONE', 'FAILED')", name="ck_cv_analyses_status"),
        CheckConstraint("overall_score BETWEEN 0 AND 100", name="ck_cv_analyses_score"),
    )


class CvSkill(Base):
    """Skills found in one CV analysis. cv_level stays here, apart from
    student_skills.assessment_level, which the CV never overwrites (S4 / D13)."""

    __tablename__ = "cv_skills"

    analysis_id: Mapped[int] = mapped_column(ForeignKey("cv_analyses.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    cv_level: Mapped[int]
    found_in: Mapped[list[str]] = mapped_column(JSON)
    matched_terms: Mapped[list[str]] = mapped_column(JSON)
    __table_args__ = (CheckConstraint("cv_level BETWEEN 1 AND 3", name="ck_cv_skills_level"),)


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    sender: Mapped[str] = mapped_column(String(10))
    content: Mapped[str] = mapped_column(Text)
    # The mentor's whole structured reply (reason, next actions, sources...); empty for the student.
    reply: Mapped[dict | None] = mapped_column(JSON)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (CheckConstraint("sender IN ('student', 'mentor')", name="ck_messages_sender"),)


class KnowledgeBaseEntry(Base):
    __tablename__ = "knowledge_base_entries"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    position: Mapped[int]
    title: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(100))
    track: Mapped[str] = mapped_column(String(100))
    questions_en: Mapped[str] = mapped_column(Text)
    title_ar: Mapped[str] = mapped_column(Text)
    content_ar: Mapped[str] = mapped_column(Text)
    content_ar_status: Mapped[str] = mapped_column(String(30))
    source_name: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str] = mapped_column(Text)
    embedding_model: Mapped[str] = mapped_column(String(100))
    # Fingerprint of the chunks and the model: unchanged entries are not embedded again.
    chunks_hash: Mapped[str] = mapped_column(String(64))


class KnowledgeBaseChunk(Base):
    __tablename__ = "knowledge_base_chunks"

    entry_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_base_entries.id", ondelete="CASCADE"), primary_key=True
    )
    chunk_index: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[bytes] = mapped_column(LargeBinary)  # normalized little-endian float32 values
