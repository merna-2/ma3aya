"""Add Aya's taxonomy v5 skill aliases to the backend lookup table."""

import sqlalchemy as sa
from alembic import op

revision = "0010_aliases_v5"
down_revision = "0009_alias_changes"
branch_labels = None
depends_on = None

# (alias, skill_id). These are the 10 additions in taxonomy v5 (PR #26).
# Aliases are stored casefolded, matching migrations 0005, 0006, and 0009.
ADDED = [
    ("offline storage", "local_storage_offline"),
    ("offline functionality", "local_storage_offline"),
    ("network traffic", "networking_basics"),
    ("network protocols", "networking_basics"),
    ("network protocol", "networking_basics"),
    ("linear regression", "ml_fundamentals"),
    ("decision tree", "ml_fundamentals"),
    ("decision trees", "ml_fundamentals"),
    ("clustering techniques", "ml_fundamentals"),
    ("clustering algorithms", "ml_fundamentals"),
]

aliases = sa.table(
    "skill_aliases",
    sa.column("alias", sa.String()),
    sa.column("skill_id", sa.String()),
)


def upgrade():
    bind = op.get_bind()
    alias_names = [alias for alias, _ in ADDED]
    existing = set(
        bind.execute(
            sa.select(aliases.c.alias).where(aliases.c.alias.in_(alias_names))
        ).scalars()
    )
    if existing:
        raise RuntimeError(
            "Migration 0010 expected these aliases to be new, but they already exist: "
            + ", ".join(sorted(existing))
        )

    op.bulk_insert(
        aliases,
        [{"alias": alias, "skill_id": skill_id} for alias, skill_id in ADDED],
    )


def downgrade():
    bind = op.get_bind()
    for alias, skill_id in ADDED:
        bind.execute(
            aliases.delete().where(
                sa.and_(
                    aliases.c.alias == alias,
                    aliases.c.skill_id == skill_id,
                )
            )
        )
