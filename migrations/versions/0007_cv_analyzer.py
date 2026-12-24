"""CV Analyzer: cv_analyses (one row per uploaded CV) and cv_skills (Nayera, S3).

cv_level lives in cv_skills, apart from student_skills.assessment_level (S4 / D13).
"""

import sqlalchemy as sa
from alembic import op

revision = "0007_cv_analyzer"
down_revision = "0006_skill_aliases"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "cv_analyses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.String(36), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("file_type", sa.String(10), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("step", sa.String(30), nullable=True),
        sa.Column("evaluation", sa.String(10), nullable=True),
        sa.Column("overall_score", sa.Integer(), nullable=True),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("error", sa.JSON(), nullable=True),
        sa.Column("analyzer_version", sa.String(30), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('PROCESSING', 'DONE', 'FAILED')", name="ck_cv_analyses_status"),
        sa.CheckConstraint("overall_score BETWEEN 0 AND 100", name="ck_cv_analyses_score"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id"),
    )
    op.create_index("ix_cv_analyses_student_id", "cv_analyses", ["student_id"])
    op.create_table(
        "cv_skills",
        sa.Column("analysis_id", sa.Integer(), nullable=False),
        sa.Column("skill_id", sa.String(50), nullable=False),
        sa.Column("cv_level", sa.Integer(), nullable=False),
        sa.Column("found_in", sa.JSON(), nullable=False),
        sa.Column("matched_terms", sa.JSON(), nullable=False),
        sa.CheckConstraint("cv_level BETWEEN 1 AND 3", name="ck_cv_skills_level"),
        sa.ForeignKeyConstraint(["analysis_id"], ["cv_analyses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("analysis_id", "skill_id"),
    )


def downgrade():
    op.drop_table("cv_skills")
    op.drop_index("ix_cv_analyses_student_id", table_name="cv_analyses")
    op.drop_table("cv_analyses")
