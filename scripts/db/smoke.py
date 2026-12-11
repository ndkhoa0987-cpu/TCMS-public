"""B01-02 smoke checks against isolated TCMS DEV or TEST databases."""
import argparse
from datetime import datetime

from sqlalchemy.exc import IntegrityError

from app.db import migration_engine

EXPECTED_TEXT = "Tiếng Việt — học phí"
EXPECTED_DATE = "2026-12-10T14:30:00+07:00"


def verify_database(engine):
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE #contract (code INT NULL, label NVARCHAR(100) NOT NULL, "
            "lesson_at DATETIMEOFFSET(0) NOT NULL)"
        )
        connection.exec_driver_sql(
            "CREATE UNIQUE INDEX UX_contract_code ON #contract(code) WHERE code IS NOT NULL"
        )
        for code in (None, None, 10):
            connection.exec_driver_sql(
                "INSERT INTO #contract VALUES (?, ?, CAST(? AS DATETIMEOFFSET(0)))",
                (code, EXPECTED_TEXT, EXPECTED_DATE),
            )
        row = connection.exec_driver_sql(
            "SELECT label, CONVERT(VARCHAR(40), lesson_at, 127), DATEPART(TZOFFSET, lesson_at) FROM #contract WHERE code = 10"
        ).one()
        assert row.label == EXPECTED_TEXT, row
        assert datetime.fromisoformat(row[1]) == datetime.fromisoformat(EXPECTED_DATE), row
        assert row[2] == 420, row
        assert connection.exec_driver_sql(
            "SELECT COUNT(*) FROM #contract WHERE code IS NULL"
        ).scalar_one() == 2
        try:
            connection.exec_driver_sql(
                "INSERT INTO #contract SELECT TOP (1) code, label, lesson_at FROM #contract WHERE code = 10"
            )
        except IntegrityError as error:
            if error.orig.args[0] != "23000":
                raise
        else:
            raise AssertionError("Duplicate non-NULL value was accepted")

        connection.exec_driver_sql(
            "IF OBJECT_ID('dbo.tcms_smoke_fixture', 'U') IS NULL "
            "CREATE TABLE dbo.tcms_smoke_fixture (id CHAR(32) PRIMARY KEY)"
        )
    with engine.connect() as connection:
        transaction = connection.begin()
        probe_id = "0" * 32
        connection.exec_driver_sql("INSERT INTO dbo.tcms_smoke_fixture VALUES (?)", (probe_id,))
        transaction.rollback()
        assert connection.exec_driver_sql(
            "SELECT COUNT(*) FROM dbo.tcms_smoke_fixture WHERE id = ?", (probe_id,)
        ).scalar_one() == 0
    print("SQL Server Unicode, DATETIMEOFFSET, filtered unique index and rollback: PASS")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("contracts", "seed", "check", "absent"))
    parser.add_argument("fixture_id", nargs="?")
    args = parser.parse_args()
    if args.operation != "contracts" and (
        args.fixture_id is None or len(args.fixture_id) != 32 or not args.fixture_id.isalnum()
    ):
        parser.error("fixture_id must be 32 alphanumeric characters")

    engine = migration_engine()
    if args.operation == "contracts":
        verify_database(engine)
        return
    with engine.begin() as connection:
        if args.operation == "seed":
            connection.exec_driver_sql("INSERT INTO dbo.tcms_smoke_fixture VALUES (?)", (args.fixture_id,))
        elif args.operation == "check":
            deleted = connection.exec_driver_sql(
                "DELETE FROM dbo.tcms_smoke_fixture WHERE id = ?", (args.fixture_id,)
            ).rowcount
            assert deleted == 1, "Fixture did not survive the restart"
        else:
            count = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM dbo.tcms_smoke_fixture WHERE id = ?", (args.fixture_id,)
            ).scalar_one()
            assert count == 0, "Fixture leaked into the other environment"
    print(f"SQL Server fixture {args.operation}: PASS")


if __name__ == "__main__":
    main()
