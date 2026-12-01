"""Add the azure_oid column to your users table (Microsoft id, saved on the first Microsoft login).

This is the same change as add_azure_oid.sql, written as an Alembic migration.
Use this file if your project uses Alembic; otherwise use add_azure_oid.sql.

  1. Copy this file into alembic/versions/
  2. Set TABLE below to your users table name (same as USERS_TABLE in azure_sso.py)
  3. Set down_revision to your latest revision id (run: alembic heads)
  4. Run: alembic upgrade head
"""
from alembic import op

TABLE = "users"  # CHANGE if your users table has another name

revision = "add_azure_oid"
down_revision = "CHANGE_ME_latest_revision_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(f"ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS azure_oid TEXT")
    op.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS {TABLE}_azure_oid_key ON {TABLE} (azure_oid) WHERE azure_oid IS NOT NULL")


def downgrade() -> None:
    op.execute(f"DROP INDEX IF EXISTS {TABLE}_azure_oid_key")
    op.execute(f"ALTER TABLE {TABLE} DROP COLUMN IF EXISTS azure_oid")
