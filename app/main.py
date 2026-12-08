
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session

from . import models, schemas
from .database import engine, get_db


# Create database tables
models.Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="VendorVault",
    description="Contractor document management system",
    version="0.2.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to VendorVault!",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


# Add contractor
@app.post(
    "/contractors",
    response_model=schemas.ContractorResponse,
    status_code=201
)
def create_contractor(
    contractor: schemas.ContractorCreate,
    db: Session = Depends(get_db)
):

    new_contractor = models.Contractor(**contractor.model_dump())

    db.add(new_contractor)
    db.commit()
    db.refresh(new_contractor)

    return new_contractor


# Get all contractors
@app.get("/contractors", response_model=list[schemas.ContractorResponse])
def get_contractors(db: Session = Depends(get_db)):

    contractors = db.query(models.Contractor).all()

    return contractors


# Get contractor by ID
@app.get("/contractors/{contractor_id}", response_model=schemas.ContractorResponse)
def get_contractor(
    contractor_id: int,
    db: Session = Depends(get_db)
):

    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == contractor_id
    ).first()

    if contractor is None:
        raise HTTPException(
            status_code=404,
            detail="Contractor not found"
        )

    return contractor


# PATCH - Update contractor
@app.patch("/contractors/{contractor_id}", response_model=schemas.ContractorResponse)
def update_contractor(
    contractor_id: int,
    contractor_data: schemas.ContractorUpdate,
    db: Session = Depends(get_db)
):

    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == contractor_id
    ).first()

    if contractor is None:
        raise HTTPException(
            status_code=404,
            detail="Contractor not found"
        )

    update_data = contractor_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No update data provided"
        )

    for key, value in update_data.items():
        setattr(contractor, key, value)

    db.commit()
    db.refresh(contractor)

    return contractor


# Delete contractor
@app.delete("/contractors/{contractor_id}")
def delete_contractor(
    contractor_id: int,
    db: Session = Depends(get_db)
):

    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == contractor_id
    ).first()

    if contractor is None:
        raise HTTPException(
            status_code=404,
            detail="Contractor not found"
        )

    db.delete(contractor)
    db.commit()

    return {"message": "Contractor deleted successfully"}
