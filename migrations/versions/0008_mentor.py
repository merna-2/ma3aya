"""Store mentor conversations and the mentor knowledge base."""

from alembic import op
import sqlalchemy as sa

revision = "0008_mentor"
down_revision = "0007_cv_analyzer"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "conversations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_conversations_student_id", "conversations", ["student_id"])
    op.create_table(
        "messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conversation_id", sa.Integer(), sa.ForeignKey("conversations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("sender", sa.String(10), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("reply", sa.JSON()),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("sender IN ('student', 'mentor')", name="ck_messages_sender"),
    )
    op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"])
    op.create_table(
        "knowledge_base_entries",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("track", sa.String(100), nullable=False),
        sa.Column("questions_en", sa.Text(), nullable=False),
        sa.Column("title_ar", sa.Text(), nullable=False),
        sa.Column("content_ar", sa.Text(), nullable=False),
        sa.Column("content_ar_status", sa.String(30), nullable=False),
        sa.Column("source_name", sa.Text(), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("embedding_model", sa.String(100), nullable=False),
        sa.Column("chunks_hash", sa.String(64), nullable=False),
    )
    op.create_table(
        "knowledge_base_chunks",
        sa.Column("entry_id", sa.String(100), sa.ForeignKey("knowledge_base_entries.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("chunk_index", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", sa.LargeBinary(), nullable=False),
    )


def downgrade():
    op.drop_table("knowledge_base_chunks")
    op.drop_table("knowledge_base_entries")
    op.drop_table("messages")
    op.drop_table("conversations")
