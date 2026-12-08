
from sqlalchemy import Column, Integer, String
from .database import Base


class Contractor(Base):

    __tablename__ = "contractors"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), nullable=False)

    company_name = Column(String(150), nullable=True)

    email = Column(String(150), nullable=True)

    phone = Column(String(15), nullable=True)

    service_type = Column(String(100), nullable=False)
