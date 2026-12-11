"""SQL Server connections, environment guards and request-scoped sessions."""
import os
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import TARGETS, DatabaseConfig

DRIVER = "ODBC Driver 18 for SQL Server"


def alembic_config():
    return Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))


@lru_cache(maxsize=1)
def expected_schema_heads():
    return frozenset(ScriptDirectory.from_config(alembic_config()).get_heads())


def checked_target(*, allow_production=False):
    environment = os.environ["APP_ENV"]
    database = os.environ["DB_NAME"]
    if TARGETS.get(environment) != database:
        raise RuntimeError("Database does not match the TCMS environment")
    if environment == "prod" and not allow_production:
        raise RuntimeError("This operation is restricted to TCMS DEV and TEST")
    return environment, database


def sql_engine(database, username, password):
    if not username or not password:
        raise RuntimeError("Database credentials are required")
    config = DatabaseConfig.from_environment()
    url = URL.create(
        "mssql+pyodbc",
        username=username,
        password=password,
        host=config.host,
        port=config.port,
        database=database,
        query={
            "driver": DRIVER,
            "Encrypt": config.encrypt,
            "TrustServerCertificate": config.trust_server_certificate,
        },
    )
    return create_engine(
        url, poolclass=NullPool, connect_args={"timeout": 3}, hide_parameters=True
    )


def verify_identity(connection):
    expected = checked_target(allow_production=True)
    row = connection.exec_driver_sql(
        "SELECT environment_name, DB_NAME() FROM dbo.tcms_environment WHERE id = 1"
    ).one_or_none()
    if row is None or tuple(row) != expected:
        raise RuntimeError("Database identity does not match the TCMS environment")


def verify_schema_revision(connection):
    revisions = connection.exec_driver_sql("SELECT version_num FROM dbo.alembic_version")
    if frozenset(revisions.scalars()) != expected_schema_heads():
        raise RuntimeError("Database schema does not match the TCMS release")


def runtime_engine():
    _, database = checked_target(allow_production=True)
    return sql_engine(database, os.environ["DB_USER"], os.environ["DB_PASSWORD"])


@lru_cache(maxsize=1)
def runtime_session_factory():
    return sessionmaker(bind=runtime_engine(), expire_on_commit=False)


def get_db_session() -> Iterator[Session]:
    """Yield a fresh session that rolls back uncommitted work on close."""
    with runtime_session_factory()() as session:
        yield session


def migration_engine():
    environment, database = checked_target()
    engine = sql_engine(database, f"tcms_{environment}_migrate", os.environ["DB_MIGRATION_PASSWORD"])
    with engine.connect() as connection:
        verify_identity(connection)
    return engine
