"""Run B01-04 schema checks against the approved SQL Server TEST target."""
import os
from datetime import datetime
from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from app.db import checked_target, migration_engine, verify_schema_revision


def assert_rejected(connection, sql, parameters, constraint):
    try:
        connection.exec_driver_sql(sql, parameters)
    except IntegrityError as error:
        if error.orig.args[0] != "23000" or constraint not in str(error.orig):
            raise
    else:
        raise AssertionError(f"{constraint} accepted an invalid row")


def verify_seed(connection):
    teacher = connection.exec_driver_sql(
        "SELECT full_name, user_id, status FROM dbo.teachers WHERE code = N'DEMO-TEACHER-001'"
    ).one()
    assert tuple(teacher) == ("Giáo viên mẫu", None, "ACTIVE")
    audit = connection.exec_driver_sql(
        "SELECT actor_user_id, ISJSON(changes) FROM dbo.audit_events "
        "WHERE action = N'SEED_DEMO' AND entity_type = N'teacher' AND entity_key = N'DEMO-TEACHER-001'"
    ).one()
    assert tuple(audit) == (None, 1)


def verify_constraints(connection, fixture):
    user_sql = (
        "INSERT INTO dbo.users (username, password_hash, role, is_active) "
        "OUTPUT INSERTED.id VALUES (?, N'unusable-fixture-hash', ?, 0)"
    )
    user_id = connection.exec_driver_sql(user_sql, (fixture, "TEACHER")).scalar_one()
    assert_rejected(connection, user_sql, (fixture, "TEACHER"), "uq_users_username")
    assert_rejected(connection, user_sql, (fixture + "-role", "OTHER"), "ck_users_role")

    teacher_sql = "INSERT INTO dbo.teachers (code, full_name, user_id, status) VALUES (?, ?, ?, ?)"
    for suffix, linked_user in (("-a", None), ("-b", None), ("-c", user_id)):
        connection.exec_driver_sql(teacher_sql, (fixture + suffix, "Giáo viên thử nghiệm", linked_user, "ACTIVE"))
    assert_rejected(
        connection, teacher_sql, (fixture + "-a", "Mẫu", None, "ACTIVE"), "uq_teachers_code"
    )
    assert_rejected(
        connection, teacher_sql, (fixture + "-d", "Mẫu", user_id, "ACTIVE"), "ux_teachers_user_id"
    )
    assert_rejected(
        connection, teacher_sql, (fixture + "-e", "Mẫu", -1, "ACTIVE"), "fk_teachers_user_id"
    )
    assert_rejected(
        connection, teacher_sql, (fixture + "-f", "Mẫu", None, "OTHER"), "ck_teachers_status"
    )

    audit_sql = (
        "INSERT INTO dbo.audit_events (actor_user_id, action, entity_type, entity_key, changes) "
        "VALUES (?, N'TEST', N'teacher', ?, ?)"
    )
    connection.exec_driver_sql(audit_sql, (user_id, fixture, '{"synthetic":true}'))
    assert_rejected(connection, audit_sql, (user_id, fixture, "invalid-json"), "ck_audit_events_changes_json")
    assert_rejected(connection, audit_sql, (-1, fixture, None), "fk_audit_events_actor_user_id")
    delete_rules = connection.exec_driver_sql(
        "SELECT name, delete_referential_action_desc FROM sys.foreign_keys "
        "WHERE parent_object_id IN (OBJECT_ID(N'dbo.teachers'), OBJECT_ID(N'dbo.audit_events'))"
    )
    assert {name: action for name, action in delete_rules} == {
        "fk_teachers_user_id": "NO_ACTION",
        "fk_audit_events_actor_user_id": "NO_ACTION",
    }
    row = connection.exec_driver_sql(
        "SELECT CONVERT(VARCHAR(40), created_at, 127), "
        "CONVERT(VARCHAR(40), SWITCHOFFSET(created_at, '+07:00'), 127), "
        "DATEPART(TZOFFSET, created_at), DATEPART(TZOFFSET, SWITCHOFFSET(created_at, '+07:00')) "
        "FROM dbo.audit_events WHERE entity_key = ?", (fixture,)
    ).one()
    assert datetime.fromisoformat(row[0]) == datetime.fromisoformat(row[1])
    assert (row[2], row[3]) == (0, 420)

    large_id = 9_007_199_254_740_993
    connection.exec_driver_sql("CREATE TABLE #baseline_id_probe (id BIGINT NOT NULL)")
    connection.exec_driver_sql("INSERT INTO #baseline_id_probe (id) VALUES (?)", (large_id,))
    round_trip = connection.exec_driver_sql(
        "SELECT id, CONVERT(VARCHAR(20), id) FROM #baseline_id_probe"
    ).one()
    assert tuple(round_trip) == (large_id, str(large_id))


def main():
    environment, _ = checked_target()
    if environment != "test" or os.environ.get("DB_HOST") != "db":
        raise SystemExit("Baseline verification requires the Compose TEST database")
    fixture = f"QA-{uuid4().hex[:20]}"
    engine = migration_engine()
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                verify_schema_revision(connection)
                verify_seed(connection)
                verify_constraints(connection, fixture)
            finally:
                transaction.rollback()
        with engine.connect() as connection:
            assert connection.exec_driver_sql(
                "SELECT COUNT(*) FROM dbo.users WHERE username = ?", (fixture,)
            ).scalar_one() == 0
            assert connection.exec_driver_sql(
                "SELECT COUNT(*) FROM dbo.teachers WHERE code LIKE ?", (fixture + "%",)
            ).scalar_one() == 0
            assert connection.exec_driver_sql(
                "SELECT COUNT(*) FROM dbo.audit_events WHERE entity_key = ?", (fixture,)
            ).scalar_one() == 0
    finally:
        engine.dispose()
    print("Baseline revision, seed, Unicode, UTC/+07:00, BIGINT, UNIQUE/FK/CHECK and rollback: PASS")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        raise SystemExit(f"Baseline verification failed ({type(error).__name__}).") from None
