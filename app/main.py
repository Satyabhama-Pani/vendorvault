
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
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
from sqlalchemy.exc import IntegrityError
from .security import (
    hash_password,
    verify_password,
    create_access_token,
    verify_access_token
)

security_scheme = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
    db: Session = Depends(get_db)
):
    token = credentials.credentials

    payload = verify_access_token(token)

    if not payload:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user_id = payload.get("sub")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid token payload"
        )

    user = db.query(models.User).filter(
        models.User.id == int(user_id)
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    if user.status != "approved":
        raise HTTPException(
            status_code=403,
            detail="Account is not approved"
        )

    return user


def get_current_admin(
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    return current_user


def get_current_contractor(
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role != "contractor":
        raise HTTPException(
            status_code=403,
            detail="Contractor access required"
        )

    if not current_user.contractor_id:
        raise HTTPException(
            status_code=403,
            detail="Contractor profile not linked to account"
        )

    return current_user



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


# Get logged-in contractor's own profile
@app.get(
    "/contractor/me",
    response_model=schemas.ContractorResponse
)
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_contractor)
):

    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == current_user.contractor_id
    ).first()

    if not contractor:
        raise HTTPException(
            status_code=404,
            detail="Contractor profile not found"
        )

    return contractor


# Update logged-in contractor's own profile
@app.patch(
    "/contractor/me",
    response_model=schemas.ContractorResponse
)
def update_my_profile(
    contractor_data: schemas.ContractorSelfUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_contractor)
):

    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == current_user.contractor_id
    ).first()

    if not contractor:
        raise HTTPException(
            status_code=404,
            detail="Contractor profile not found"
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


# Contractor Dashboard Statistics
@app.get("/contractor/dashboard/stats")
def get_contractor_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_contractor)
):

    today = date.today()
    next_30_days = today + timedelta(days=30)

    documents = db.query(models.Document).filter(
        models.Document.contractor_id == current_user.contractor_id
    ).all()

    total_documents = len(documents)
    expiring_soon = 0
    valid_documents = 0
    expired_documents = 0

    for document in documents:

        if document.expiry_date is None:
            continue

        if document.expiry_date < today:
            expired_documents += 1

        elif document.expiry_date <= next_30_days:
            expiring_soon += 1

        else:
            valid_documents += 1

    return {
        "total_documents": total_documents,
        "expiring_soon": expiring_soon,
        "valid_documents": valid_documents,
        "expired_documents": expired_documents
    }


# Contractor Recent Documents
@app.get("/contractor/dashboard/recent-documents")
def get_contractor_recent_documents(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_contractor)
):

    documents = db.query(models.Document).filter(
        models.Document.contractor_id == current_user.contractor_id
    ).order_by(
        models.Document.upload_date.desc(),
        models.Document.id.desc()
    ).limit(5).all()

    recent_documents = []

    for document in documents:
        recent_documents.append({
            "id": document.id,
            "document_name": document.document_name,
            "upload_date": document.upload_date,
            "expiry_date": document.expiry_date
        })

    return recent_documents


# Contractor Registration
@app.post("/register", status_code=201)
def register_contractor(
    user_data: schemas.UserRegister,
    db: Session = Depends(get_db)
):
    email = str(user_data.email).lower()

    # Check whether email is already registered
    existing_user = db.query(models.User).filter(
        models.User.email.ilike(email)
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered"
        )

    # Prevent duplicate contractor profiles
    existing_contractor = db.query(models.Contractor).filter(
        models.Contractor.email.ilike(email)
    ).first()

    if existing_contractor:
        raise HTTPException(
            status_code=409,
            detail="A contractor profile with this email already exists"
        )

    try:
        # Create contractor profile
        new_contractor = models.Contractor(
            name=user_data.name,
            company_name=user_data.company_name,
            email=email,
            phone=user_data.phone,
            service_type=user_data.service_type
        )

        db.add(new_contractor)
        db.flush()

        # Create user account
        new_user = models.User(
            email=email,
            hashed_password=hash_password(user_data.password),
            role="contractor",
            status="pending",
            contractor_id=new_contractor.id
        )

        db.add(new_user)
        db.commit()

        return {
            "message": "Registration successful. Awaiting admin approval.",
            "status": "pending"
        }

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email is already registered"
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Registration failed"
        )


# User Login
@app.post("/login")
def login_user(
    user_data: schemas.UserLogin,
    db: Session = Depends(get_db)
):
    email = str(user_data.email).lower()

    user = db.query(models.User).filter(
        models.User.email == email
    ).first()

    if not user or not verify_password(
        user_data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if user.status != "approved":
        raise HTTPException(
            status_code=403,
            detail="Your account is awaiting admin approval"
        )

    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "role": user.role
        }
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# Get all pending contractor registrations
@app.get("/admin/pending-contractors")
def get_pending_contractors(
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin)
):
    results = db.query(
        models.User,
        models.Contractor
    ).join(
        models.Contractor,
        models.User.contractor_id == models.Contractor.id
    ).filter(
        models.User.role == "contractor",
        models.User.status == "pending"
    ).order_by(
        models.User.id.desc()
    ).all()

    pending_contractors = []

    for user, contractor in results:
        pending_contractors.append({
            "user_id": user.id,
            "contractor_id": contractor.id,
            "name": contractor.name,
            "company_name": contractor.company_name,
            "email": user.email,
            "phone": contractor.phone,
            "service_type": contractor.service_type,
            "status": user.status
        })

    return pending_contractors


# Approve contractor registration
@app.patch("/admin/approve-contractor/{user_id}")
def approve_contractor(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin)
):
    user = db.query(models.User).filter(
        models.User.id == user_id,
        models.User.role == "contractor"
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Contractor account not found"
        )

    if user.status == "approved":
        raise HTTPException(
            status_code=400,
            detail="Contractor is already approved"
        )

    if user.status != "pending":
        raise HTTPException(
            status_code=400,
            detail="Only pending accounts can be approved"
        )

    user.status = "approved"

    db.commit()
    db.refresh(user)

    return {
        "message": "Contractor approved successfully",
        "user_id": user.id,
        "status": user.status
    }

# Add contractor
@app.post(
    "/contractors",
    response_model=schemas.ContractorResponse,
    status_code=201
)
def create_contractor(
    contractor: schemas.ContractorCreate,
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin)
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
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin)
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
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin)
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
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin)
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
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin)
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
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    document_name = document_name.strip()
    # Check upload permissions
    if current_user.role == "contractor":
        if current_user.contractor_id != contractor_id:
            raise HTTPException(
            status_code=403,
            detail="You can only upload documents to your own profile"
        )

    elif current_user.role != "admin":
        raise HTTPException(
        status_code=403,
        detail="Access denied"
    )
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
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    # Check document access permissions
    if current_user.role == "contractor":
        if current_user.contractor_id != contractor_id:
            raise HTTPException(
            status_code=403,
            detail="You can only view your own documents"
        )

    elif current_user.role != "admin":
        raise HTTPException(
        status_code=403,
        detail="Access denied"
    )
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
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    document = db.query(models.Document).filter(
        models.Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )
    # Check document access permissions
    if current_user.role == "contractor":
        if current_user.contractor_id != document.contractor_id:
            raise HTTPException(
            status_code=403,
            detail="You can only download your own documents"
        )

    elif current_user.role != "admin":
        raise HTTPException(
        status_code=403,
        detail="Access denied"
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
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin)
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
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin)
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
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin)
):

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

# Recent Contractors
@app.get(
    "/dashboard/recent-contractors",
    response_model=list[schemas.ContractorResponse]
)
def get_recent_contractors(
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin)
):

    contractors = db.query(
        models.Contractor
    ).order_by(
        models.Contractor.id.desc()
    ).limit(5).all()

    return contractors



# Recent Documents
@app.get("/dashboard/recent-documents")
def get_recent_documents(
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin)
):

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
def get_all_documents(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):

    query = db.query(
        models.Document,
        models.Contractor.name,
        models.Contractor.company_name
    ).join(
        models.Contractor,
        models.Document.contractor_id == models.Contractor.id
    )

    if current_user.role == "contractor":
        if not current_user.contractor_id:
            raise HTTPException(
                status_code=403,
                detail="Contractor profile not linked to account"
            )

        query = query.filter(
            models.Document.contractor_id == current_user.contractor_id
        )

    elif current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )

    results = query.order_by(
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
def get_expiry_status(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):

    today = date.today()
    next_30_days = today + timedelta(days=30)

    query = db.query(
        models.Document,
        models.Contractor.name,
        models.Contractor.company_name
    ).join(
        models.Contractor,
        models.Document.contractor_id == models.Contractor.id
    ).filter(
        models.Document.expiry_date.isnot(None)
    )

    if current_user.role == "contractor":
        if not current_user.contractor_id:
            raise HTTPException(
                status_code=403,
                detail="Contractor profile not linked to account"
            )

        query = query.filter(
            models.Document.contractor_id == current_user.contractor_id
        )

    elif current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )

    results = query.all()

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