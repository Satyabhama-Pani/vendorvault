
from sqlalchemy import Column, Integer, String, ForeignKey, Date
from .database import Base
from sqlalchemy.orm import relationship

class Contractor(Base):

    __tablename__ = "contractors"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), nullable=False)

    company_name = Column(String(150), nullable=True)

    email = Column(String(150), nullable=True)

    phone = Column(String(15), nullable=True)

    service_type = Column(String(100), nullable=False)

    documents = relationship("Document", back_populates="contractor")

class Document(Base):
    __tablename__ = "documents"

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

    contractor = relationship("Contractor", back_populates="documents")


class User(Base):

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    email = Column(String(150), unique=True, nullable=False, index=True)

    hashed_password = Column(String(255), nullable=False)

    role = Column(String(20), nullable=False, default="contractor")

    status = Column(String(20), nullable=False, default="pending")

    contractor_id = Column(
        Integer,
        ForeignKey("contractors.id"),
        nullable=True,
        unique=True
    )

    contractor = relationship("Contractor")

