"""Provision the approved DEV or TEST database and its isolated logins."""
import os

from app.db import checked_target, sql_engine, verify_identity


def ensure_login(connection, name, password):
    exists = connection.exec_driver_sql(
        "SELECT SUSER_ID(?)", (name,)
    ).scalar_one()
    if exists is None:
        escaped = password.replace("'", "''")
        connection.exec_driver_sql(f"CREATE LOGIN [{name}] WITH PASSWORD = N'{escaped}'")


def main():
    environment, database = checked_target()
    if os.environ.get("DB_HOST") != "db":
        raise RuntimeError("Provisioning requires the Compose db service")
    runtime = f"tcms_{environment}_app"
    migration = f"tcms_{environment}_migrate"
    admin_password = os.environ["MSSQL_SA_PASSWORD"]
    runtime_password = os.environ["DB_PASSWORD"]
    migration_password = os.environ["DB_MIGRATION_PASSWORD"]
    passwords = (admin_password, runtime_password, migration_password)
    if not all(passwords) or len(set(passwords)) != len(passwords):
        raise RuntimeError("Separate bootstrap, runtime and migration passwords are required")
    master = sql_engine("master", "sa", admin_password)
    target = sql_engine(database, "sa", admin_password)

    with master.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        lock = connection.exec_driver_sql(
            "SET NOCOUNT ON; DECLARE @rc int; "
            "EXEC @rc = sp_getapplock @Resource = ?, @LockMode = 'Exclusive', "
            "@LockOwner = 'Session', @LockTimeout = 10000; SELECT @rc",
            (f"tcms-provision-{database}",),
        ).scalar_one()
        if lock < 0:
            raise RuntimeError("Could not acquire the database provisioning lock")
        created = connection.exec_driver_sql("SELECT DB_ID(?)", (database,)).scalar_one() is None
        if not created:
            with target.connect() as existing:
                verify_identity(existing)

        ensure_login(connection, runtime, runtime_password)
        ensure_login(connection, migration, migration_password)

        if created:
            connection.exec_driver_sql(f"CREATE DATABASE [{database}]")
            with target.begin() as database_connection:
                database_connection.exec_driver_sql(
                    "CREATE TABLE dbo.tcms_environment ("
                    "id TINYINT PRIMARY KEY CHECK (id = 1), environment_name VARCHAR(4) NOT NULL)"
                )
                database_connection.exec_driver_sql(
                    "INSERT INTO dbo.tcms_environment VALUES (1, ?)", (environment,)
                )

        with target.begin() as database_connection:
            for login in (runtime, migration):
                database_connection.exec_driver_sql(
                    f"IF USER_ID(N'{login}') IS NULL CREATE USER [{login}] FOR LOGIN [{login}]"
                )
            database_connection.exec_driver_sql(
                f"GRANT SELECT ON dbo.tcms_environment TO [{runtime}]"
            )
            database_connection.exec_driver_sql(
                f"IF OBJECT_ID(N'dbo.alembic_version', N'U') IS NOT NULL "
                f"GRANT SELECT ON dbo.alembic_version TO [{runtime}]"
            )
            for role in ("db_ddladmin", "db_datareader", "db_datawriter"):
                database_connection.exec_driver_sql(
                    f"IF IS_ROLEMEMBER(N'{role}', N'{migration}') <> 1 "
                    f"ALTER ROLE [{role}] ADD MEMBER [{migration}]"
                )
            verify_identity(database_connection)
    print(f"TCMS {environment} database and isolated service logins ready.")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Provisioning failed. Check the environment, database identity and credentials.") from None
