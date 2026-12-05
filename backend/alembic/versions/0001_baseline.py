"""Baseline migration (citext extension only).

Revision ID: 0001_baseline
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create citext extension."""
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")


def downgrade() -> None:
    """Drop citext extension."""
    op.execute("DROP EXTENSION IF EXISTS citext")
