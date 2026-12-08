
from pydantic import BaseModel, ConfigDict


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
