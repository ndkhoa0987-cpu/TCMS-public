"""Run guarded SQL Server migrations and synthetic seeds."""
import argparse
import os

from alembic import command

from app.db import alembic_config, migration_engine, verify_identity, verify_schema_revision


def lock_migrations(connection):
    result = connection.exec_driver_sql(
        "SET NOCOUNT ON; DECLARE @rc int; "
        "EXEC @rc = sys.sp_getapplock @Resource = N'tcms-schema', @LockMode = 'Exclusive', "
        "@LockOwner = 'Transaction', @LockTimeout = 10000; SELECT @rc"
    ).scalar_one()
    if result < 0:
        raise RuntimeError("A TCMS migration or seed is already running")


def seed_demo(connection):
    verify_schema_revision(connection)
    demo_code = "DEMO-TEACHER-001"
    present = connection.exec_driver_sql(
        "SELECT id FROM dbo.teachers WHERE code = ?", (demo_code,)
    ).scalar_one_or_none()
    if present is None:
        connection.exec_driver_sql(
            "INSERT INTO dbo.teachers (code, full_name, subject_label) VALUES (?, ?, ?)",
            (demo_code, "Giáo viên mẫu", "Toán"),
        )
        connection.exec_driver_sql(
            "INSERT INTO dbo.audit_events (action, entity_type, entity_key, changes) VALUES (?, ?, ?, ?)",
            ("SEED_DEMO", "teacher", demo_code, '{"synthetic":true}'),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("upgrade", "current", "sql", "seed"), nargs="?", default="upgrade")
    operation = parser.parse_args().operation
    config = alembic_config()
    if operation == "sql":
        command.upgrade(config, "head", sql=True)
        return

    if os.environ.get("DB_HOST") != "db":
        raise RuntimeError("Migration requires the Compose db service")
    engine = migration_engine()
    try:
        with engine.begin() as connection:
            verify_identity(connection)
            config.attributes["connection"] = connection
            if operation == "current":
                command.current(config)
                return
            lock_migrations(connection)
            if operation == "upgrade":
                command.upgrade(config, "head")
                verify_schema_revision(connection)
            else:
                seed_demo(connection)
    finally:
        engine.dispose()
    print(f"TCMS database {operation}: OK")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        raise SystemExit(
            f"Database operation failed ({type(error).__name__}). "
            "Check the target, credentials and schema revision before retrying."
        ) from None
