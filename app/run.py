import os

import uvicorn
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.runtime.migration import MigrationContext

from app.database import make_session_factory
from app.settings import REVISIONS, Settings


def main():
    settings = Settings.from_env()
    config = Config("alembic.ini")
    target = REVISIONS[settings.release]
    scripts = ScriptDirectory.from_config(config)
    allowed = {revision.revision for revision in scripts.walk_revisions(head=target)}
    with make_session_factory(settings.database_url)() as db:
        current = MigrationContext.configure(db.connection()).get_current_revision()
    if current is None or current in allowed:
        command.upgrade(config, target)
    elif current not in {revision.revision for revision in scripts.walk_revisions()}:
        raise RuntimeError(f"Unrecognized database revision: {current}")
    # An older API release can read its tables on a newer schema without downgrading data.
    uvicorn.run(
        "app.main:create_app", factory=True,
        host=os.getenv("API_HOST", "127.0.0.1"), port=int(os.getenv("API_PORT", "8000")),
    )


if __name__ == "__main__":
    main()
