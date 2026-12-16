from alembic import context
from sqlalchemy import create_engine, pool

from app.models import Base
from app.settings import Settings

config = context.config
target_metadata = Base.metadata


def run_migrations():
    url = Settings.from_env().database_url
    options = {
        "target_metadata": config.attributes.get("target_metadata", target_metadata),
        "compare_type": True,
    }
    if context.is_offline_mode():
        context.configure(url=url, literal_binds=True, **options)
        with context.begin_transaction():
            context.run_migrations()
    else:
        engine = create_engine(url, poolclass=pool.NullPool)
        with engine.connect() as connection:
            context.configure(connection=connection, **options)
            with context.begin_transaction():
                context.run_migrations()


run_migrations()
