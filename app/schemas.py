
from datetime import date

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    EmailStr,
    field_validator,
)


class ContractorCreate(BaseModel):

    name: str = Field(min_length=2, max_length=100)
    company_name: str | None = Field(default=None, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, pattern=r"^[0-9]{10,15}$")
    service_type: str = Field(min_length=2, max_length=100)

    @field_validator("name", "service_type", mode="before")
    @classmethod
    def validate_required_text(cls, value):
        if not isinstance(value, str):
            raise ValueError("This field must be text.")

        value = value.strip()

        if len(value) < 2:
            raise ValueError("Must contain at least 2 characters.")

        return value

    @field_validator("company_name", mode="before")
    @classmethod
    def validate_company_name(cls, value):
        if value is not None:
            value = value.strip()
            return value or None
        return value

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value):
        if value is not None:
            if not isinstance(value, str):
                raise ValueError("Phone must be text.")
            value = value.strip()
        return value


class ContractorUpdate(BaseModel):

    name: str | None = Field(default=None, min_length=2, max_length=100)
    company_name: str | None = Field(default=None, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, pattern=r"^[0-9]{10,15}$")
    service_type: str | None = Field(default=None, min_length=2, max_length=100)

    @field_validator("name", "service_type", mode="before")
    @classmethod
    def validate_required_text(cls, value):
        if value is None:
            raise ValueError("This field cannot be null.")

        if not isinstance(value, str):
            raise ValueError("This field must be text.")

        value = value.strip()

        if len(value) < 2:
            raise ValueError("Must contain at least 2 characters.")

        return value

    @field_validator("company_name", mode="before")
    @classmethod
    def validate_company_name(cls, value):
        if value is not None:
            value = value.strip()
            return value or None
        return value

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value):
        if value is not None:
            if not isinstance(value, str):
                raise ValueError("Phone must be text.")
            value = value.strip()
        return value


class ContractorSelfUpdate(BaseModel):

    name: str | None = Field(default=None, min_length=2, max_length=100)
    company_name: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, pattern=r"^[0-9]{10,15}$")
    service_type: str | None = Field(default=None, min_length=2, max_length=100)

    @field_validator("name", "service_type", mode="before")
    @classmethod
    def validate_required_text(cls, value):
        if value is None:
            raise ValueError("This field cannot be null.")

        if not isinstance(value, str):
            raise ValueError("This field must be text.")

        value = value.strip()

        if len(value) < 2:
            raise ValueError("Must contain at least 2 characters.")

        return value

    @field_validator("company_name", mode="before")
    @classmethod
    def validate_company_name(cls, value):
        if value is not None:
            value = value.strip()
            return value or None
        return value

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value):
        if value is not None:
            if not isinstance(value, str):
                raise ValueError("Phone must be text.")
            value = value.strip()
        return value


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

    @field_validator("name", "service_type", mode="before")
    @classmethod
    def validate_required_text(cls, value):
        if not isinstance(value, str):
            raise ValueError("This field must be text.")

        value = value.strip()

        if len(value) < 2:
            raise ValueError("Must contain at least 2 characters.")

        return value

    @field_validator("company_name", mode="before")
    @classmethod
    def validate_company_name(cls, value):
        if value is not None:
            value = value.strip()
            return value or None
        return value

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value):
        if not isinstance(value, str):
            raise ValueError("Phone must be text.")
        return value.strip()


class UserLogin(BaseModel):

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
