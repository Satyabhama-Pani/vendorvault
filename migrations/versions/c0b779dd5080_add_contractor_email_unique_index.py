
"""add contractor email unique index

Revision ID: c0b779dd5080
Revises: 09d132621789
"""

from alembic import op

revision = "c0b779dd5080"
down_revision = "09d132621789"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE UNIQUE INDEX uq_contractors_email_ci
        ON contractors (lower(trim(email)))
        WHERE email IS NOT NULL AND trim(email) != ''
    """)


def downgrade() -> None:
    op.execute("""
        DROP INDEX uq_contractors_email_ci
    """)
