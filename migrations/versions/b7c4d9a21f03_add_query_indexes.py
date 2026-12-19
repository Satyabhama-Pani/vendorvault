"""Add indexes for existing VendorVault query patterns.

Speed only, no schema/behaviour change:
- documents by contractor + expiry (contractor dashboard, expiry page,
  reminder generation, document lists)
- documents by expiry date (admin expiry status, reminders)
- notifications by user + created_at (notification panel)

Revision ID: b7c4d9a21f03
Revises: 58c0dcda500d
"""
from typing import Sequence, Union

from alembic import op

revision: str = "b7c4d9a21f03"
down_revision: Union[str, Sequence[str], None] = "58c0dcda500d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_documents_contractor_expiry",
        "documents",
        ["contractor_id", "expiry_date"],
    )
    op.create_index(
        "ix_documents_expiry_date",
        "documents",
        ["expiry_date"],
    )
    op.create_index(
        "ix_notifications_document",
        "notifications",
        ["document_id"],
    )
    op.create_index(
        "ix_documents_upload_id",
        "documents",
        ["upload_date", "id"],
    )
    op.create_index(
        "ix_notifications_user_created",
        "notifications",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_user_created", table_name="notifications")
    op.drop_index("ix_documents_upload_id", table_name="documents")
    op.drop_index("ix_notifications_document", table_name="notifications")
    op.drop_index("ix_documents_expiry_date", table_name="documents")
    op.drop_index("ix_documents_contractor_expiry", table_name="documents")
