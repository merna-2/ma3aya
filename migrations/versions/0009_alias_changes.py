"""Add taxonomy v4 skill aliases and repoint shell scripting."""

from alembic import op
import sqlalchemy as sa

revision = "0009_alias_changes"
down_revision = "0008_mentor"
branch_labels = None
depends_on = None


ADDED = [
    {"alias": 'applied statistics', "skill_id": 'statistics' },
    {"alias": 'bottom navigation', "skill_id": 'mobile_state_nav' },
    {"alias": 'built visualizations', "skill_id": 'data_viz' },
    {"alias": 'centralized logging', "skill_id": 'monitoring_logging' },
    {"alias": 'cleaned a dataset', "skill_id": 'data_cleaning' },
    {"alias": 'cleaned and preprocessed', "skill_id": 'data_cleaning' },
    {"alias": 'cleaned data', "skill_id": 'data_cleaning' },
    {"alias": 'cleaned dataset', "skill_id": 'data_cleaning' },
    {"alias": 'cleaned datasets', "skill_id": 'data_cleaning' },
    {"alias": 'collected logs', "skill_id": 'monitoring_logging' },
    {"alias": 'created visualizations', "skill_id": 'data_viz' },
    {"alias": 'database tables', "skill_id": 'db_design' },
    {"alias": 'evaluated models', "skill_id": 'model_evaluation' },
    {"alias": 'evaluating models', "skill_id": 'model_evaluation' },
    {"alias": 'express api', "skill_id": 'nodejs_express' },
    {"alias": 'express app', "skill_id": 'nodejs_express' },
    {"alias": 'express backend', "skill_id": 'nodejs_express' },
    {"alias": 'express server', "skill_id": 'nodejs_express' },
    {"alias": 'front end tests', "skill_id": 'frontend_testing' },
    {"alias": 'front-end tests', "skill_id": 'frontend_testing' },
    {"alias": 'frontend tests', "skill_id": 'frontend_testing' },
    {"alias": 'interactive visualizations', "skill_id": 'data_viz' },
    {"alias": 'log aggregation', "skill_id": 'monitoring_logging' },
    {"alias": 'log collection', "skill_id": 'monitoring_logging' },
    {"alias": 'mobile responsive', "skill_id": 'responsive_design' },
    {"alias": 'mysql tables', "skill_id": 'db_design' },
    {"alias": 'node api', "skill_id": 'nodejs_express' },
    {"alias": 'node backend', "skill_id": 'nodejs_express' },
    {"alias": 'node server', "skill_id": 'nodejs_express' },
    {"alias": 'offline mode', "skill_id": 'local_storage_offline' },
    {"alias": 'offline support', "skill_id": 'local_storage_offline' },
    {"alias": 'postgresql tables', "skill_id": 'db_design' },
    {"alias": 'preprocessed a dataset', "skill_id": 'data_cleaning' },
    {"alias": 'preprocessed data', "skill_id": 'data_cleaning' },
    {"alias": 'preprocessed dataset', "skill_id": 'data_cleaning' },
    {"alias": 'responsive layout', "skill_id": 'responsive_design' },
    {"alias": 'responsive layouts', "skill_id": 'responsive_design' },
    {"alias": 'responsive on mobile', "skill_id": 'responsive_design' },
    {"alias": 'responsive on phones', "skill_id": 'responsive_design' },
    {"alias": 'responsive pages', "skill_id": 'responsive_design' },
    {"alias": 'responsive styling', "skill_id": 'responsive_design' },
    {"alias": 'screen navigation', "skill_id": 'mobile_state_nav' },
    {"alias": 'scripts for automation', "skill_id": 'scripting_automation' },
    {"alias": 'server monitoring', "skill_id": 'monitoring_logging' },
    {"alias": 'sql tables', "skill_id": 'db_design' },
    {"alias": 'statistics and probability', "skill_id": 'statistics' },
    {"alias": 'tab layout', "skill_id": 'mobile_state_nav' },
    {"alias": 'tab navigation', "skill_id": 'mobile_state_nav' },
    {"alias": 'table design', "skill_id": 'db_design' },
    {"alias": 'using statistics', "skill_id": 'statistics' },
    {"alias": 'visualizations of', "skill_id": 'data_viz' },
    {"alias": 'work offline', "skill_id": 'local_storage_offline' },
    {"alias": 'works offline', "skill_id": 'local_storage_offline' },
]

REPOINT_ALIAS = 'shell scripting'
OLD_SKILL_ID = 'linux_cli'
NEW_SKILL_ID = 'scripting_automation'

skill_aliases = sa.table(
    "skill_aliases",
    sa.column("alias", sa.String()),
    sa.column("skill_id", sa.String()),
)


def upgrade():
    bind = op.get_bind()
    op.bulk_insert(skill_aliases, ADDED)
    bind.execute(
        skill_aliases.update()
        .where(
            sa.and_(
                skill_aliases.c.alias == REPOINT_ALIAS,
                skill_aliases.c.skill_id == OLD_SKILL_ID,
            )
        )
        .values(skill_id=NEW_SKILL_ID)
    )


def downgrade():
    bind = op.get_bind()
    bind.execute(
        skill_aliases.update()
        .where(
            sa.and_(
                skill_aliases.c.alias == REPOINT_ALIAS,
                skill_aliases.c.skill_id == NEW_SKILL_ID,
            )
        )
        .values(skill_id=OLD_SKILL_ID)
    )
    for item in ADDED:
        bind.execute(
            skill_aliases.delete().where(
                sa.and_(
                    skill_aliases.c.alias == item["alias"],
                    skill_aliases.c.skill_id == item["skill_id"],
                )
            )
        )
