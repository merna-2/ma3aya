"""Import Aya's December taxonomy while keeping legacy catalog rows."""

import csv
from pathlib import Path

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

revision = "0005_aya_taxonomy"
down_revision = "0004_readiness_evidence"
branch_labels = None
depends_on = None

DATA = Path(__file__).resolve().parents[1] / "data" / "0005_aya_taxonomy"
DIFFICULTY = {"easy": 1, "medium": 2, "hard": 3}


def rows(filename):
    with (DATA / filename).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def upsert(bind, table, entries, keys, preserved=()):
    insert = sqlite_insert if bind.dialect.name == "sqlite" else postgres_insert
    statement = insert(table).values(entries)
    values = {
        name: statement.excluded[name] for name in entries[0]
        if name not in keys and name not in preserved
    }
    bind.execute(statement.on_conflict_do_update(index_elements=keys, set_=values))


def upgrade():
    op.add_column("careers", sa.Column("description", sa.Text()))
    op.add_column("careers", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("skills", sa.Column("category", sa.String(100)))
    op.add_column("skills", sa.Column("description", sa.Text()))
    op.add_column("skills", sa.Column("difficulty_level", sa.Integer()))
    op.add_column("skills", sa.Column("is_core", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("skills", sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("skill_prerequisites", sa.Column("legacy_catalog", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("skill_prerequisites", sa.Column("current_catalog", sa.Boolean(), nullable=False, server_default=sa.false()))
    with op.batch_alter_table("career_required_skills") as batch:
        batch.alter_column("market_demand", existing_type=sa.Float(), nullable=True)
        batch.add_column(sa.Column("requirement_type", sa.String(16)))
        batch.add_column(sa.Column("alternative_group", sa.String(64)))
        batch.add_column(sa.Column("catalog_position", sa.Integer()))
    with op.batch_alter_table("question_bank") as batch:
        batch.add_column(sa.Column("career_id", sa.String(50)))
        batch.create_foreign_key("fk_question_bank_career_id", "careers", ["career_id"], ["id"])
        batch.add_column(sa.Column("difficulty", sa.String(10)))
        batch.add_column(sa.Column("catalog_position", sa.Integer()))
        batch.add_column(sa.Column("explanation", sa.Text()))
    op.add_column("roadmaps", sa.Column("uses_legacy_taxonomy", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.create_table(
        "career_skill_demand",
        sa.Column("career_id", sa.String(50), sa.ForeignKey("careers.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("skill_id", sa.String(50), sa.ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("demand_score", sa.Float()),
        sa.Column("source", sa.String(100), nullable=False),
        sa.CheckConstraint("demand_score BETWEEN 0 AND 1", name="ck_career_skill_demand_score"),
    )
    seed_catalog(op.get_bind())


def seed_catalog(bind):
    metadata = sa.MetaData()
    metadata.reflect(bind=bind, only=[
        "careers", "skills", "skill_aliases", "skill_prerequisites",
        "career_required_skills", "career_skill_demand", "question_bank",
    ])
    tables = metadata.tables
    bind.execute(tables["careers"].update().values(is_active=False))
    upsert(bind, tables["careers"], [
        {"id": r["career_code"], "name": r["name"], "description": r["description"], "is_active": r["is_active"] == "1"}
        for r in rows("careers.csv")
    ], ["id"])
    upsert(bind, tables["skills"], [
        {"id": r["skill_code"], "name": r["name"], "category": r["category"], "description": r["description"],
         "difficulty_level": int(r["difficulty_level"]), "is_core": r["is_core"] == "1",
         "is_current": True, "estimated_hours": 4}
        for r in rows("skills.csv")
    ], ["id"], preserved=("estimated_hours",))
    aliases = {r["alias"].strip().casefold(): r["skill_code"] for r in rows("skill_aliases.csv")}
    upsert(bind, tables["skill_aliases"], [{"alias": key, "skill_id": value} for key, value in aliases.items()], ["alias"])
    upsert(bind, tables["skill_prerequisites"], [
        {"skill_id": r["skill_code"], "prerequisite_id": r["prerequisite_code"],
         "current_catalog": True, "legacy_catalog": False}
        for r in rows("skill_prerequisites.csv")
    ], ["skill_id", "prerequisite_id"], preserved=("legacy_catalog",))
    upsert(bind, tables["career_required_skills"], [
        {"career_id": r["career_code"], "skill_id": r["skill_code"], "required_level": int(r["target_level"]),
         "requirement_type": r["requirement_type"], "alternative_group": r["alternative_group"] or None,
         "catalog_position": position, "market_demand": None}
        for position, r in enumerate(rows("career_required_skills.csv"))
    ], ["career_id", "skill_id"], preserved=("market_demand",))
    upsert(bind, tables["career_skill_demand"], [
        {"career_id": r["career_code"], "skill_id": r["skill_code"],
         "demand_score": float(r["demand_score"]) if r["demand_score"] else None, "source": r["source"]}
        for r in rows("career_skill_demand.csv")
    ], ["career_id", "skill_id"])
    upsert(bind, tables["question_bank"], [
        {"id": r["question_code"], "career_id": r["career_code"], "skill_id": r["skill_code"],
         "difficulty": r["difficulty"], "level": DIFFICULTY[r["difficulty"]],
         "prompt": r["question_text"], "options": [r[f"option_{letter}"] for letter in "abcd"],
         "correct_index": "abcd".index(r["correct_option"]), "explanation": r["explanation"],
         "catalog_position": position}
        for position, r in enumerate(rows("assessment_questions.csv"))
    ], ["id"])


def downgrade():
    raise NotImplementedError("Restore a pre-upgrade backup to revert the catalog data migration.")
