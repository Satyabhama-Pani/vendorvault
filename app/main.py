
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4
from . import models, schemas
from .database import engine, get_db
from pypdf import PdfReader
from io import BytesIO

# Create database tables
models.Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="VendorVault",
    description="Contractor document management system",
    version="0.2.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500"
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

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
    try:
        new_contractor = models.Contractor(**contractor.model_dump())

        db.add(new_contractor)
        db.commit()
        db.refresh(new_contractor)

        return new_contractor

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create contractor"
        )


# Get all contractors
@app.get("/contractors", response_model=list[schemas.ContractorResponse])
def get_contractors(
    name: str | None = None,
    company_name: str | None = None,
    service_type: str | None = None,
    db: Session = Depends(get_db)
):
    query = db.query(models.Contractor)

    if name:
        query = query.filter(
            models.Contractor.name.ilike(f"%{name}%")
        )

    if company_name:
        query = query.filter(
            models.Contractor.company_name.ilike(f"%{company_name}%")
        )

    if service_type:
        query = query.filter(
            models.Contractor.service_type.ilike(f"%{service_type}%")
        )

    contractors = query.all()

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

@app.post(
    "/contractors/{contractor_id}/documents",
    response_model=schemas.DocumentResponse,
    status_code=201
)
def upload_document(
    contractor_id: int,
    document_name: str = Form(
    ...,
    min_length=2,
    max_length=150
),
    file: UploadFile = File(...),
    expiry_date: date | None = Form(None),
    db: Session = Depends(get_db)
):
    document_name = document_name.strip()

    if len(document_name) < 2:
        raise HTTPException(
        status_code=422,
        detail="Document name must contain at least 2 characters"
    )
    # 1. Check contractor exists
    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == contractor_id
    ).first()

    if contractor is None:
        raise HTTPException(
            status_code=404,
            detail="Contractor not found"
        )

    # 2. Validate PDF extension
    if not file.filename or Path(file.filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed"
        )

    # 3. Validate PDF content type
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=400,
            detail="Invalid file type"
        )

    # 4. Read and validate PDF content
    file_content = file.file.read(10 * 1024 * 1024 + 1)

    if not file_content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file"
        )

    if len(file_content) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="File size cannot exceed 10 MB"
        )
    # Validate PDF structure
    try:
        pdf_reader = PdfReader(BytesIO(file_content), strict=True)

        if len(pdf_reader.pages) == 0:
            raise HTTPException(
                status_code=400,
                detail="PDF must contain at least one page"
            )

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Corrupted or invalid PDF file"
        )
    # 5. Generate unique filename
    unique_filename = f"{uuid4().hex}.pdf"
    file_path = UPLOAD_DIR / unique_filename

    # 6. Save file
    file_path.write_bytes(file_content)

    # 7. Save document details in database
    new_document = models.Document(
        contractor_id=contractor_id,
        document_name=document_name,
        file_name=unique_filename,
        file_path=str(file_path),
        upload_date=date.today(),
        expiry_date=expiry_date
    )

    try:
        db.add(new_document)
        db.commit()
        db.refresh(new_document)
    except Exception:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=500,
            detail="Could not save document"
        )

    return new_document

@app.get(
    "/contractors/{contractor_id}/documents",
    response_model=list[schemas.DocumentResponse]
)
def get_documents(
    contractor_id: int,
    db: Session = Depends(get_db)
):
    # Check contractor exists
    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == contractor_id
    ).first()

    if contractor is None:
        raise HTTPException(
            status_code=404,
            detail="Contractor not found"
        )

    # Get all documents of contractor
    documents = db.query(models.Document).filter(
        models.Document.contractor_id == contractor_id
    ).all()

    return documents

@app.get("/documents/{document_id}/download")
def download_document(
    document_id: int,
    db: Session = Depends(get_db)
):
    document = db.query(models.Document).filter(
        models.Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    upload_dir = UPLOAD_DIR.resolve()
    file_path = Path(document.file_path).resolve()

    # Ensure the requested file is inside uploads directory
    try:
        file_path.relative_to(upload_dir)
    except ValueError:
        raise HTTPException(
            status_code=403,
            detail="Access to this file is not allowed"
        )

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="File not found on server"
        )

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=file_path.name
    )
@app.delete("/documents/{document_id}")
def delete_document(
    document_id: int,
    db: Session = Depends(get_db)
):
    document = db.query(models.Document).filter(
        models.Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    file_path = Path(document.file_path)

    if file_path.is_file():
        file_path.unlink()

    db.delete(document)
    db.commit()

    return {
        "message": "Document deleted successfully"
    }

@app.patch("/documents/{document_id}/expiry")
def update_document_expiry(
    document_id: int,
    expiry_date: date,
    db: Session = Depends(get_db)
):
    document = db.query(models.Document).filter(
        models.Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    document.expiry_date = expiry_date

    db.commit()
    db.refresh(document)

    return {
        "message": "Expiry date updated successfully",
        "document_id": document.id,
        "expiry_date": document.expiry_date
    }


# Dashboard Statistics
@app.get("/dashboard/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):

    today = date.today()
    next_30_days = today + timedelta(days=30)

    # Total contractors
    total_contractors = db.query(
        models.Contractor
    ).count()

    # Total documents
    total_documents = db.query(
        models.Document
    ).count()

    # Documents with expiry dates
    documents = db.query(
        models.Document
    ).filter(
        models.Document.expiry_date.isnot(None)
    ).all()

    expiring_soon = 0
    valid_documents = 0
    expired_documents = 0

    for document in documents:

        if document.expiry_date < today:
            expired_documents += 1

        elif document.expiry_date <= next_30_days:
            expiring_soon += 1

        else:
            valid_documents += 1

    return {
        "total_contractors": total_contractors,
        "total_documents": total_documents,
        "expiring_soon": expiring_soon,
        "valid_documents": valid_documents,
        "expired_documents": expired_documents
    }


# Recent Contractors
@app.get(
    "/dashboard/recent-contractors",
    response_model=list[schemas.ContractorResponse]
)
def get_recent_contractors(db: Session = Depends(get_db)):

    contractors = db.query(
        models.Contractor
    ).order_by(
        models.Contractor.id.desc()
    ).limit(5).all()

    return contractors



# Recent Documents
@app.get("/dashboard/recent-documents")
def get_recent_documents(db: Session = Depends(get_db)):

    results = db.query(
        models.Document,
        models.Contractor.name
    ).join(
        models.Contractor,
        models.Document.contractor_id == models.Contractor.id
    ).order_by(
        models.Document.upload_date.desc(),
        models.Document.id.desc()
    ).limit(5).all()

    recent_documents = []

    for document, contractor_name in results:
        recent_documents.append({
            "id": document.id,
            "document_name": document.document_name,
            "contractor_name": contractor_name,
            "upload_date": document.upload_date,
            "expiry_date": document.expiry_date
        })

    return recent_documents

@app.get("/documents")
def get_all_documents(db: Session = Depends(get_db)):

    results = db.query(
        models.Document,
        models.Contractor.name,
        models.Contractor.company_name
    ).join(
        models.Contractor,
        models.Document.contractor_id == models.Contractor.id
    ).order_by(
        models.Document.id.desc()
    ).all()

    documents = []

    for document, contractor_name, company_name in results:

        documents.append({
            "id": document.id,
            "contractor_id": document.contractor_id,
            "contractor_name": contractor_name,
            "company_name": company_name,
            "document_name": document.document_name,
            "file_name": document.file_name,
            "upload_date": document.upload_date,
            "expiry_date": document.expiry_date
        })

    return documents

@app.get("/documents/expiry-status")
def get_expiry_status(db: Session = Depends(get_db)):

    today = date.today()
    next_30_days = today + timedelta(days=30)

    results = db.query(
        models.Document,
        models.Contractor.name,
        models.Contractor.company_name
    ).join(
        models.Contractor,
        models.Document.contractor_id == models.Contractor.id
    ).filter(
        models.Document.expiry_date.isnot(None)
    ).all()

    expired = []
    expiring_soon = []
    valid = []

    for document, contractor_name, company_name in results:

        document_data = {
            "id": document.id,
            "contractor_id": document.contractor_id,
            "contractor_name": contractor_name,
            "company_name": company_name,
            "document_name": document.document_name,
            "file_name": document.file_name,
            "upload_date": document.upload_date,
            "expiry_date": document.expiry_date
        }

        if document.expiry_date < today:
            expired.append(document_data)

        elif document.expiry_date <= next_30_days:
            expiring_soon.append(document_data)

        else:
            valid.append(document_data)

    return {
        "expired": expired,
        "expiring_soon": expiring_soon,
        "valid": valid
    }