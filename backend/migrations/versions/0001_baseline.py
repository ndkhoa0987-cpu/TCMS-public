"""Create the users, teachers and audit events tables from ERD 06."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None

UTC_NOW = sa.text("TODATETIMEOFFSET(SYSUTCDATETIME(), '+00:00')")


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger, sa.Identity(), nullable=False),
        sa.Column("username", sa.Unicode(100), nullable=False),
        sa.Column("password_hash", sa.Unicode(255), nullable=False),
        sa.Column("role", sa.Unicode(16), nullable=False),
        sa.Column("is_active", mssql.BIT, nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", mssql.DATETIMEOFFSET(precision=3), nullable=False, server_default=UTC_NOW),
        sa.Column("updated_at", mssql.DATETIMEOFFSET(precision=3), nullable=False, server_default=UTC_NOW),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("username", name="uq_users_username"),
        sa.CheckConstraint("role IN (N'ADMIN', N'TEACHER')", name="ck_users_role"),
        schema="dbo",
    )
    op.create_table(
        "teachers",
        sa.Column("id", sa.BigInteger, sa.Identity(), nullable=False),
        sa.Column("user_id", sa.BigInteger),
        sa.Column("code", sa.Unicode(32), nullable=False),
        sa.Column("full_name", sa.Unicode(200), nullable=False),
        sa.Column("phone", sa.Unicode(32)),
        sa.Column("email", sa.Unicode(254)),
        sa.Column("subject_label", sa.Unicode(100)),
        sa.Column("status", sa.Unicode(16), nullable=False, server_default=sa.text("N'ACTIVE'")),
        sa.Column("notes", mssql.NVARCHAR(None)),
        sa.Column("created_at", mssql.DATETIMEOFFSET(precision=3), nullable=False, server_default=UTC_NOW),
        sa.Column("updated_at", mssql.DATETIMEOFFSET(precision=3), nullable=False, server_default=UTC_NOW),
        sa.PrimaryKeyConstraint("id", name="pk_teachers"),
        sa.ForeignKeyConstraint(["user_id"], ["dbo.users.id"], name="fk_teachers_user_id"),
        sa.UniqueConstraint("code", name="uq_teachers_code"),
        sa.CheckConstraint("status IN (N'ACTIVE', N'INACTIVE')", name="ck_teachers_status"),
        schema="dbo",
    )
    op.create_index(
        "ux_teachers_user_id",
        "teachers",
        ["user_id"],
        schema="dbo",
        unique=True,
        mssql_where=sa.text("user_id IS NOT NULL"),
    )
    op.create_table(
        "audit_events",
        sa.Column("id", sa.BigInteger, sa.Identity(), nullable=False),
        sa.Column("actor_user_id", sa.BigInteger),
        sa.Column("action", sa.Unicode(64), nullable=False),
        sa.Column("entity_type", sa.Unicode(64), nullable=False),
        sa.Column("entity_key", sa.Unicode(200), nullable=False),
        sa.Column("reason", mssql.NVARCHAR(None)),
        sa.Column("changes", mssql.NVARCHAR(None)),
        sa.Column("correlation_key", mssql.UNIQUEIDENTIFIER),
        sa.Column("created_at", mssql.DATETIMEOFFSET(precision=3), nullable=False, server_default=UTC_NOW),
        sa.PrimaryKeyConstraint("id", name="pk_audit_events"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["dbo.users.id"], name="fk_audit_events_actor_user_id"),
        sa.CheckConstraint("changes IS NULL OR ISJSON(changes) = 1", name="ck_audit_events_changes_json"),
        schema="dbo",
    )
    op.create_index(
        "ix_audit_events_entity_history",
        "audit_events",
        ["entity_type", "entity_key", "created_at"],
        schema="dbo",
    )


def downgrade():
    raise RuntimeError("Baseline downgrade would remove data. Follow the database recovery runbook.")
