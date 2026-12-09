
from pydantic import BaseModel, ConfigDict
from datetime import date

class ContractorCreate(BaseModel):

    name: str
    company_name: str | None = None
    email: str | None = None
    phone: str | None = None
    service_type: str


class ContractorUpdate(BaseModel):

    name: str | None = None
    company_name: str | None = None
    email: str | None = None
    phone: str | None = None
    service_type: str | None = None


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