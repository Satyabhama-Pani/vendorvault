
from pydantic import BaseModel, ConfigDict, Field, EmailStr
from datetime import date

class ContractorCreate(BaseModel):

    name: str = Field(min_length=2, max_length=100)
    company_name: str | None = Field(default=None, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(
        default=None,
        pattern=r"^[0-9]{10,15}$"
    )
    service_type: str = Field(min_length=2, max_length=100)

class ContractorUpdate(BaseModel):

    name: str | None = None
    company_name: str | None = None
    email: str | None = None
    phone: str | None = None
    service_type: str | None = None


class ContractorSelfUpdate(BaseModel):

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    company_name: str | None = Field(
        default=None,
        max_length=150
    )

    phone: str | None = Field(
        default=None,
        pattern=r"^[0-9]{10,15}$"
    )

    service_type: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )


class ContractorResponse(ContractorCreate):

    id: int

    model_config = ConfigDict(from_attributes=True)

class DocumentResponse(BaseModel):
    id: int
    contractor_id: int
    document_name: str
    file_name: str
    upload_date: date
    expiry_date: date | None = None

    model_config = ConfigDict(from_attributes=True)


class UserRegister(BaseModel):

    name: str = Field(min_length=2, max_length=100)
    company_name: str | None = Field(default=None, max_length=150)
    email: EmailStr
    phone: str = Field(pattern=r"^[0-9]{10,15}$")
    service_type: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=8, max_length=128)

class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)