"""Update skill aliases to Aya's taxonomy_updated_2 (38 added, 5 removed).

The 0005 import upserts aliases and never deletes, so the five aliases Aya dropped
(they matched unrelated text: problem solving, hive, performance optimization,
charts, provider) are removed here explicitly. The lists are written
out so the migration does not depend on a CSV that may change later.
"""

import sqlalchemy as sa
from alembic import op

revision = "0006_skill_aliases"
down_revision = "0005_aya_taxonomy"
branch_labels = None
depends_on = None

# (alias, skill_id); aliases are stored casefolded, as in 0005.
ADDED = [
    ("rds", "cloud_basics"),
    ("vpc", "cloud_basics"),
    ("docker", "docker"),
    ("fastapi", "fastapi"),
    ("git", "git"),
    ("eks", "kubernetes"),
    ("flutter hive", "local_storage_offline"),
    ("hive database", "local_storage_offline"),
    ("flutter provider", "mobile_state_nav"),
    ("flutter state management", "mobile_state_nav"),
    ("mobile state management", "mobile_state_nav"),
    ("provider package", "mobile_state_nav"),
    ("cloudwatch", "monitoring_logging"),
    ("computer networking", "networking_basics"),
    ("computer networks", "networking_basics"),
    ("chromadb", "nlp_basics"),
    ("faiss", "nlp_basics"),
    ("langchain", "nlp_basics"),
    ("prompt engineering", "nlp_basics"),
    ("rag", "nlp_basics"),
    ("retrieval augmented generation", "nlp_basics"),
    ("vector database", "nlp_basics"),
    ("vector databases", "nlp_basics"),
    ("node js", "nodejs_express"),
    ("object oriented", "oop"),
    ("oop", "oop"),
    ("ef core", "orm"),
    ("entity framework", "orm"),
    ("entity framework core", "orm"),
    ("push notification", "push_notifications"),
    ("push notifications", "push_notifications"),
    ("postman", "rest_api"),
    ("bash script", "scripting_automation"),
    ("bash scripting", "scripting_automation"),
    ("bash scripts", "scripting_automation"),
    ("statistics", "statistics"),
    ("page speed", "web_performance"),
    ("web performance optimization", "web_performance"),
]

REMOVED = [
    ("charts", "data_viz"),
    ("problem solving", "dsa"),
    ("hive", "local_storage_offline"),
    ("provider", "mobile_state_nav"),
    ("performance optimization", "web_performance"),
]

aliases = sa.table("skill_aliases", sa.column("alias", sa.String), sa.column("skill_id", sa.String))


def _delete(pairs):
    for alias, skill_id in pairs:
        op.execute(aliases.delete().where(aliases.c.alias == alias, aliases.c.skill_id == skill_id))


def upgrade():
    _delete(REMOVED)
    existing = {row[0] for row in op.get_bind().execute(sa.select(aliases.c.alias))}
    op.bulk_insert(aliases, [{"alias": a, "skill_id": s} for a, s in ADDED if a not in existing])


def downgrade():
    _delete(ADDED)
    op.bulk_insert(aliases, [{"alias": a, "skill_id": s} for a, s in REMOVED])
