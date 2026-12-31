"""Use the development database unless tests inject a dedicated connection."""

from alembic import context
from sqlalchemy import Connection

from causaliq.storage import database


def migrate(connection: Connection) -> None:
    """Apply revisions inside a PostgreSQL transaction."""
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


provided = context.config.attributes.get("connection")
if provided is None:
    with database().connect() as connection:
        migrate(connection)
else:
    migrate(provided)
