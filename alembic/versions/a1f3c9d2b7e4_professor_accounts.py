"""Professor accounts: approval status and email verification

Existing accounts start pending and unverified on purpose: registration used to
be open, so none of them can be assumed to be trustworthy.

Revision ID: a1f3c9d2b7e4
Revises: 85d76b6d1531
"""
from alembic import op
import sqlalchemy as sa

revision = "a1f3c9d2b7e4"
down_revision = "85d76b6d1531"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "admins", sa.Column("status", sa.String(20), nullable=False, server_default="pending")
    )
    op.add_column("admins", sa.Column("email_verified_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("admins", "email_verified_at")
    op.drop_column("admins", "status")
