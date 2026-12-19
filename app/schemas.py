
from datetime import date

from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    EmailStr,
    field_validator,
)


class ContractorCreate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=100)
    company_name: str | None = Field(default=None, max_length=150)
    email: Annotated[EmailStr, Field(max_length=150)] | None = None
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
            if not isinstance(value, str):
                raise ValueError("Company name must be text.")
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

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=100)
    company_name: str | None = Field(default=None, max_length=150)
    email: Annotated[EmailStr, Field(max_length=150)] | None = None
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
            if not isinstance(value, str):
                raise ValueError("Company name must be text.")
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

    model_config = ConfigDict(extra="forbid")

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
            if not isinstance(value, str):
                raise ValueError("Company name must be text.")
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


class ContractorResponse(BaseModel):
    # Plain types on purpose: legacy rows must never fail response
    # validation and take down a whole list endpoint.
    id: int
    name: str
    company_name: str | None = None
    email: str | None = None
    phone: str | None = None
    service_type: str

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

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=100)
    company_name: str | None = Field(default=None, max_length=150)
    email: Annotated[EmailStr, Field(max_length=150)]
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
            if not isinstance(value, str):
                raise ValueError("Company name must be text.")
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

    model_config = ConfigDict(extra="forbid")

    email: Annotated[EmailStr, Field(max_length=150)]
    password: str = Field(min_length=1, max_length=128)


class ChangePassword(BaseModel):
    """Change own password while signed in (no reset flow).

    Length rules match registration: new password 8-128 characters.
    Values are never echoed back: the app's validation handler strips
    submitted input from 422 responses.
    """

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
