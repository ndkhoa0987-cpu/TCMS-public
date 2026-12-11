"""Configure Alembic for SQL Server."""
from alembic import context


def run_migrations():
    if context.is_offline_mode():
        context.configure(dialect_name="mssql", version_table_schema="dbo")
    else:
        connection = context.config.attributes.get("connection")
        if connection is None:
            raise RuntimeError("Run online migrations through scripts.db.migrate")
        context.configure(connection=connection, version_table_schema="dbo")

    with context.begin_transaction():
        context.run_migrations()


run_migrations()
