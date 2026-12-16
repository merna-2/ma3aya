"""Store question outcomes for new assessment submissions."""

from alembic import op
import sqlalchemy as sa

revision = "0004_readiness_evidence"
down_revision = "0003_roadmap"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "assessment_question_results",
        sa.Column("assessment_id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.String(70), nullable=False),
        sa.Column("question_level", sa.Integer(), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["assessment_id"], ["assessments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("assessment_id", "question_id"),
    )


def downgrade():
    op.drop_table("assessment_question_results")
