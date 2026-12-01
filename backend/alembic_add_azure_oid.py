"""Add users.azure_oid (Microsoft id, saved on the first Microsoft login).

Using Alembic? Copy this file into alembic/versions/, set down_revision to your latest
revision id (`alembic heads`), then run `alembic upgrade head`.
Not using Alembic? Run add_azure_oid.sql instead.
"""
from alembic import op

revision = "add_azure_oid"
down_revision = "CHANGE_ME_latest_revision_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS azure_oid TEXT")
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_azure_oid_key ON users (azure_oid) WHERE azure_oid IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS users_azure_oid_key")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS azure_oid")
