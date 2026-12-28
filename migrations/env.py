from alembic import context
from sqlalchemy.schema import CreateSchema

import app.models  # noqa: F401  (registers the tables on Base)
from app.core.config import DB_SCHEMA
from app.db.session import Base, engine


def include_name(name, type_, parent_names):
    """Only manage our own schema, never Supabase's (auth, storage, ...)."""
    return name == DB_SCHEMA if type_ == "schema" else True


options = {
    "target_metadata": Base.metadata,
    "include_schemas": True,
    "include_name": include_name,
    "version_table_schema": DB_SCHEMA,
}

# The connection comes from .env, through app.db.session.
if context.is_offline_mode():
    context.configure(url=engine.url, literal_binds=True, **options)
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine.connect() as connection:
        # The schema must exist before Alembic can store its version table there.
        connection.execute(CreateSchema(DB_SCHEMA, if_not_exists=True))
        connection.commit()
        context.configure(connection=connection, **options)
        with context.begin_transaction():
            context.run_migrations()
