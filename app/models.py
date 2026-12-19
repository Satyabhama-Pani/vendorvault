from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    ForeignKey,
    Date,
    CheckConstraint,
    Index,
    and_,
    func,
    Boolean,
    DateTime,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .database import Base


class Contractor(Base):

    __tablename__ = "contractors"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), nullable=False)

    company_name = Column(String(150), nullable=True)

    email = Column(String(150), nullable=True)

    phone = Column(String(15), nullable=True)

    service_type = Column(String(100), nullable=False)

    # A contractor cannot be deleted while documents or
    # a linked user account still exist.
    documents = relationship(
        "Document",
        back_populates="contractor",
        passive_deletes="all"
    )

    user = relationship(
        "User",
        back_populates="contractor",
        uselist=False
    )

Index(
    "uq_contractors_email_ci",
    func.lower(func.trim(Contractor.email)),
    unique=True,
    sqlite_where=and_(
        Contractor.email.is_not(None),
        func.trim(Contractor.email) != "",
    ),
    postgresql_where=and_(
        Contractor.email.is_not(None),
        func.trim(Contractor.email) != "",
    ),
)

class Document(Base):

    __tablename__ = "documents"

    __table_args__ = (
        Index(
            "ix_documents_contractor_expiry",
            "contractor_id",
            "expiry_date",
        ),
        Index("ix_documents_expiry_date", "expiry_date"),
        Index("ix_documents_upload_id", "upload_date", "id"),
    )

    id = Column(Integer, primary_key=True, index=True)

    contractor_id = Column(
        Integer,
       ForeignKey("contractors.id"),
        nullable=False
    )

    document_name = Column(String(150), nullable=False)

    file_name = Column(String(255), nullable=False)

    file_path = Column(String(500), nullable=False)

    upload_date = Column(Date, nullable=False)

    expiry_date = Column(Date, nullable=True)

    contractor = relationship(
        "Contractor",
        back_populates="documents"
    )


class User(Base):

    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint(
            "role IN ('admin', 'contractor')",
            name="check_user_role"
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="check_user_status"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    email = Column(
        String(150),
        unique=True,
        nullable=False,
        index=True
    )

    hashed_password = Column(String(255), nullable=False)

    role = Column(
        String(20),
        nullable=False,
        default="contractor"
    )

    status = Column(
        String(20),
        nullable=False,
        default="pending"
    )

    contractor_id = Column(
        Integer,
        ForeignKey("contractors.id"),
        nullable=True,
        unique=True
    )

    contractor = relationship(
        "Contractor",
        back_populates="user",
        uselist=False
    )

class Notification(Base):

    __tablename__ = "notifications"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "document_id",
            "reminder_days",
            name="uq_notification_user_document_stage",
        ),
        Index(
            "ix_notifications_user_created",
            "user_id",
            "created_at",
        ),
        Index("ix_notifications_document", "document_id"),
    )

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )

    document_id = Column(
        Integer,
        ForeignKey("documents.id"),
        nullable=False,
    )

    reminder_days = Column(Integer, nullable=False)

    title = Column(String(150), nullable=False)

    message = Column(String(500), nullable=False)

    is_read = Column(Boolean, nullable=False, default=False)

    email_sent = Column(Boolean, nullable=False, default=False)

    created_at = Column(
        DateTime,
        nullable=False,
        # Stored as naive UTC to match the existing column type.
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )