
import os

from supabase import create_client
from fastapi.responses import Response
import logging
import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from fastapi.responses import FileResponse, JSONResponse

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Form,
    Request,
)
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
# from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from sqlalchemy import func, case, or_
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from pypdf import PdfReader

from . import models, schemas
from .database import get_db
from .security import (
    hash_password,
    verify_password,
    create_access_token,
    verify_access_token,
    create_registration_status_token,
    verify_registration_status_token,
)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

security_scheme = HTTPBearer(auto_error=False)

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
# Supabase Storage
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY")

if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
    raise RuntimeError("Supabase Storage configuration is missing")

supabase = create_client(
    SUPABASE_URL,
    SUPABASE_SECRET_KEY,
)

STORAGE_BUCKET = "uploads"

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_LOGIN_ATTEMPTS = 5
LOGIN_BLOCK_SECONDS = 15 * 60

# Basic in-memory login protection.
# Production deployment should use Redis or a reverse-proxy rate limiter.
login_attempts = defaultdict(list)
login_blocked_until = {}


# --------------------------------------------------
# FILE PATH SECURITY
# --------------------------------------------------

def resolve_upload_path(stored_path: str) -> Path:
    """
    Resolve both older relative paths and newer absolute paths.
    Only files inside the uploads directory are allowed.
    """

    if not stored_path:
        raise HTTPException(
            status_code=400,
            detail="Invalid file path",
        )

    path = Path(stored_path)

    if not path.is_absolute():
        path = BASE_DIR / path

    path = path.resolve()
    upload_root = UPLOAD_DIR.resolve()

    try:
        path.relative_to(upload_root)
    except ValueError:
        raise HTTPException(
            status_code=403,
            detail="Access to this file is not allowed",
        )

    return path


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        security_scheme
    ),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = verify_access_token(credentials.credentials)

    if not payload:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    token_role = payload.get("role")

    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid token payload",
        )

    user = db.query(models.User).filter(
        models.User.id == user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found",
        )

    if user.role != token_role:
        raise HTTPException(
            status_code=401,
            detail="Invalid user role in token",
        )

    if user.status != "approved":
        raise HTTPException(
            status_code=403,
            detail="Account is not approved",
        )

    return user


def get_current_admin(
    current_user: models.User = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required",
        )

    return current_user


def get_current_contractor(
    current_user: models.User = Depends(get_current_user),
):
    if current_user.role != "contractor":
        raise HTTPException(
            status_code=403,
            detail="Contractor access required",
        )

    if not current_user.contractor_id:
        raise HTTPException(
            status_code=403,
            detail="Contractor profile not linked to account",
        )

    return current_user


# --------------------------------------------------
# DATABASE AND APPLICATION
# --------------------------------------------------


app = FastAPI(
    title="VendorVault",
    description="Contractor document management system",
    version="0.3.0",
)

@app.post("/notifications/generate-reminders")
def generate_expiry_reminders(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_admin),
):
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()

    print("INDIA SERVER DATE:", today)
    print("SERVER TIME:", datetime.now(ZoneInfo("Asia/Kolkata")))
    reminder_days = [30, 15, 7, 1, 0]

    documents = db.query(models.Document).filter(
        models.Document.expiry_date.isnot(None)
    ).all()

    admins = db.query(models.User).filter(
        models.User.role == "admin"
    ).all()

    created_count = 0
    print("SERVER DATE:", today)

    for document in documents:
        days_left = (document.expiry_date - today).days

        print(
            "DOCUMENT:",
            document.document_name,
            "| EXPIRY:",
            document.expiry_date,
            "| DAYS LEFT:",
            days_left
        )

    for document in documents:
        days_left = (document.expiry_date - today).days

        if days_left not in reminder_days:
            continue

        contractor_user = db.query(models.User).filter(
            models.User.contractor_id == document.contractor_id,
            models.User.role == "contractor",
        ).first()

        recipients = []

        if contractor_user:
            recipients.append(contractor_user)

        recipients.extend(admins)

        for recipient in recipients:

            existing = db.query(models.Notification).filter(
                models.Notification.user_id == recipient.id,
                models.Notification.document_id == document.id,
                models.Notification.reminder_days == days_left,
            ).first()

            if existing:
                continue

            if days_left == 0:
                title = "Document expires today"
                message = (
                    f"{document.document_name} expires today."
                )
            else:
                title = f"Document expires in {days_left} days"
                message = (
                    f"{document.document_name} will expire "
                    f"in {days_left} days."
                )

            notification = models.Notification(
                user_id=recipient.id,
                document_id=document.id,
                reminder_days=days_left,
                title=title,
                message=message,
            )

            db.add(notification)
            created_count += 1

    db.commit()

    return {
        "message": "Expiry reminders generated successfully",
        "created_count": created_count,
    }


@app.get("/notifications")
def get_notifications(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    notifications = (
        db.query(models.Notification)
        .filter(
            models.Notification.user_id == current_user.id
        )
        .order_by(models.Notification.created_at.desc())
        .all()
    )

    return [
        {
            "id": n.id,
            "document_id": n.document_id,
            "title": n.title,
            "message": n.message,
            "reminder_days": n.reminder_days,
            "is_read": n.is_read,
            "created_at": n.created_at,
        }
        for n in notifications
    ]


@app.patch("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    notification = db.query(models.Notification).filter(
        models.Notification.id == notification_id,
        models.Notification.user_id == current_user.id,
    ).first()

    if not notification:
        raise HTTPException(
            status_code=404,
            detail="Notification not found",
        )

    notification.is_read = True
    db.commit()

    return {
        "message": "Notification marked as read"
    }

# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

FRONTEND_ORIGINS = os.getenv(
    "FRONTEND_ORIGINS",
    "http://127.0.0.1:5500,http://localhost:5500"
)

allowed_origins = [
    origin.strip().rstrip("/")
    for origin in FRONTEND_ORIGINS.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------------------------
# REQUEST SIZE CHECK
# --------------------------------------------------

@app.middleware("http")
async def check_upload_request_size(request: Request, call_next):
    if (
        request.method == "POST"
        and request.url.path.endswith("/documents")
    ):
        content_length = request.headers.get("content-length")

        if content_length:
            try:
                request_size = int(content_length)
            except ValueError:
                return JSONResponse(
                    status_code=400,
                    content={"detail": "Invalid Content-Length"},
                )

            # Allow additional multipart form overhead.
            if request_size > MAX_FILE_SIZE + (1024 * 1024):
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Upload request is too large"},
                )

    return await call_next(request)


# --------------------------------------------------
# BASIC ROUTES
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to VendorVault!",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


# --------------------------------------------------
# CONTRACTOR PROFILE
# --------------------------------------------------

@app.get(
    "/contractor/me",
    response_model=schemas.ContractorResponse,
)
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_contractor),
):
    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == current_user.contractor_id
    ).first()

    if not contractor:
        raise HTTPException(
            status_code=404,
            detail="Contractor profile not found",
        )

    return contractor


@app.patch(
    "/contractor/me",
    response_model=schemas.ContractorResponse,
)
def update_my_profile(
    contractor_data: schemas.ContractorSelfUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_contractor),
):
    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == current_user.contractor_id
    ).first()

    if not contractor:
        raise HTTPException(
            status_code=404,
            detail="Contractor profile not found",
        )

    update_data = contractor_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No update data provided",
        )

    for key, value in update_data.items():
        setattr(contractor, key, value)

    try:
        db.commit()
        db.refresh(contractor)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Profile update conflicts with existing data",
        )
    except Exception:
        db.rollback()
        logger.exception("Contractor profile update failed")
        raise HTTPException(
            status_code=500,
            detail="Could not update profile",
        )

    return contractor


# --------------------------------------------------
# CONTRACTOR DASHBOARD STATISTICS
# --------------------------------------------------

@app.get("/contractor/dashboard/stats")
def get_contractor_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_contractor),
):
    today = date.today()
    next_30_days = today + timedelta(days=30)

    stats = db.query(
        func.count(models.Document.id).label("total_documents"),

        func.coalesce(
            func.sum(
                case(
                    (
                        models.Document.expiry_date < today,
                        1,
                    ),
                    else_=0,
                )
            ),
            0,
        ).label("expired_documents"),

        func.coalesce(
            func.sum(
                case(
                    (
                        models.Document.expiry_date.between(
                            today, next_30_days
                        ),
                        1,
                    ),
                    else_=0,
                )
            ),
            0,
        ).label("expiring_soon"),

        func.coalesce(
            func.sum(
                case(
                    (
                        models.Document.expiry_date > next_30_days,
                        1,
                    ),
                    else_=0,
                )
            ),
            0,
        ).label("valid_documents"),
    ).filter(
        models.Document.contractor_id == current_user.contractor_id
    ).one()

    return {
        "total_documents": stats.total_documents,
        "expiring_soon": stats.expiring_soon,
        "valid_documents": stats.valid_documents,
        "expired_documents": stats.expired_documents,
    }


@app.get("/contractor/dashboard/recent-documents")
def get_contractor_recent_documents(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_contractor),
):
    documents = db.query(models.Document).filter(
        models.Document.contractor_id == current_user.contractor_id
    ).order_by(
        models.Document.upload_date.desc(),
        models.Document.id.desc(),
    ).limit(5).all()

    return [
        {
            "id": document.id,
            "document_name": document.document_name,
            "upload_date": document.upload_date,
            "expiry_date": document.expiry_date,
        }
        for document in documents
    ]


# --------------------------------------------------
# REGISTRATION
# --------------------------------------------------

@app.post("/register", status_code=201)
def register_contractor(
    user_data: schemas.UserRegister,
    db: Session = Depends(get_db),
):
    email = str(user_data.email).strip().lower()

    existing_user = db.query(models.User).filter(
        func.lower(models.User.email) == email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered",
        )

    existing_contractor = db.query(models.Contractor).filter(
        func.lower(models.Contractor.email) == email
    ).first()

    if existing_contractor:
        raise HTTPException(
            status_code=409,
            detail="A contractor profile with this email already exists",
        )

    try:
        new_contractor = models.Contractor(
            name=user_data.name,
            company_name=user_data.company_name,
            email=email,
            phone=user_data.phone,
            service_type=user_data.service_type,
        )

        db.add(new_contractor)
        db.flush()

        new_user = models.User(
            email=email,
            hashed_password=hash_password(user_data.password),
            role="contractor",
            status="pending",
            contractor_id=new_contractor.id,
        )

        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        return {
            "message": "Registration successful. Awaiting admin approval.",
            "status": "pending",
            "status_token": create_registration_status_token(new_user.id),
        }

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email is already registered",
        )

    except Exception:
        db.rollback()
        logger.exception("Contractor registration failed")
        raise HTTPException(
            status_code=500,
            detail="Registration failed",
        )


# --------------------------------------------------
@app.get("/registration-status")
def get_registration_status(token: str, db: Session = Depends(get_db)):
    payload = verify_registration_status_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Registration status link is invalid or expired")
    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid status token")

    user = db.query(models.User).filter(
        models.User.id == user_id,
        models.User.role == "contractor",
    ).first()
    if not user:
        raise HTTPException(status_code=404, detail="Registration not found")

    if user.status == "approved":
        return {
            "status": "approved",
            "access_token": create_access_token({"sub": str(user.id), "role": "contractor"}),
            "role": "contractor",
        }
    return {"status": user.status}


# LOGIN
# --------------------------------------------------

@app.post("/login")
def login_user(
    user_data: schemas.UserLogin,
    request: Request,
    db: Session = Depends(get_db),
):
    email = str(user_data.email).strip().lower()
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:{email}"

    current_time = time.monotonic()

    blocked_until = login_blocked_until.get(rate_key)

    if blocked_until and current_time < blocked_until:
        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Please try again later.",
        )

    if blocked_until and current_time >= blocked_until:
        login_blocked_until.pop(rate_key, None)
        login_attempts.pop(rate_key, None)

    user = db.query(models.User).filter(
        func.lower(models.User.email) == email
    ).first()

    if not user or not verify_password(
        user_data.password,
        user.hashed_password,
    ):
        attempts = login_attempts[rate_key]

        # Keep only attempts within the blocking window.
        attempts[:] = [
            attempt
            for attempt in attempts
            if current_time - attempt < LOGIN_BLOCK_SECONDS
        ]

        attempts.append(current_time)

        if len(attempts) >= MAX_LOGIN_ATTEMPTS:
            login_blocked_until[rate_key] = (
                current_time + LOGIN_BLOCK_SECONDS
            )

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    if user.status != "approved":
        raise HTTPException(
            status_code=403,
            detail="Your account is awaiting admin approval",
        )

    login_attempts.pop(rate_key, None)
    login_blocked_until.pop(rate_key, None)

    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "role": user.role,
        }
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "role": user.role,
    }


# --------------------------------------------------
# ADMIN: PENDING CONTRACTORS
# --------------------------------------------------

@app.get("/admin/pending-contractors")
def get_pending_contractors(
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    results = db.query(
        models.User,
        models.Contractor,
    ).join(
        models.Contractor,
        models.User.contractor_id == models.Contractor.id,
    ).filter(
        models.User.role == "contractor",
        models.User.status == "pending",
    ).order_by(
        models.User.id.desc()
    ).all()

    return [
        {
            "user_id": user.id,
            "contractor_id": contractor.id,
            "name": contractor.name,
            "company_name": contractor.company_name,
            "email": user.email,
            "phone": contractor.phone,
            "service_type": contractor.service_type,
            "status": user.status,
        }
        for user, contractor in results
    ]


@app.patch("/admin/approve-contractor/{user_id}")
def approve_contractor(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    user = db.query(models.User).filter(
        models.User.id == user_id,
        models.User.role == "contractor",
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Contractor account not found",
        )

    if user.status == "approved":
        raise HTTPException(
            status_code=400,
            detail="Contractor is already approved",
        )

    if user.status != "pending":
        raise HTTPException(
            status_code=400,
            detail="Only pending accounts can be approved",
        )

    user.status = "approved"

    try:
        db.commit()
        db.refresh(user)
    except Exception:
        db.rollback()
        logger.exception("Contractor approval failed")
        raise HTTPException(
            status_code=500,
            detail="Could not approve contractor",
        )

    return {
        "message": "Contractor approved successfully",
        "user_id": user.id,
        "status": user.status,
    }


# --------------------------------------------------
# ADMIN: CONTRACTOR MANAGEMENT
# --------------------------------------------------


@app.post(
    "/contractors",
    response_model=schemas.ContractorResponse,
    status_code=201,
)
def create_contractor(
    contractor: schemas.ContractorCreate,
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    contractor_data = contractor.model_dump()

    # Normalize email before checking and saving.
    email = contractor_data.get("email")

    if email:
        email = str(email).strip().lower()
        contractor_data["email"] = email

        # Check existing contractor profiles.
        existing_contractor = db.query(
            models.Contractor
        ).filter(
            func.lower(models.Contractor.email) == email
        ).first()

        if existing_contractor:
            raise HTTPException(
                status_code=409,
                detail="A contractor with this email already exists",
            )

        # Check existing user accounts.
        existing_user = db.query(models.User).filter(
            func.lower(models.User.email) == email
        ).first()

        if existing_user:
            raise HTTPException(
                status_code=409,
                detail="This email is already registered to a user account",
            )

    new_contractor = models.Contractor(**contractor_data)

    try:
        db.add(new_contractor)
        db.commit()
        db.refresh(new_contractor)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Contractor could not be created due to conflicting data",
        )

    except Exception:
        db.rollback()
        logger.exception("Contractor creation failed")
        raise HTTPException(
            status_code=500,
            detail="Could not create contractor",
        )

    return new_contractor

@app.get(
    "/contractors",
    response_model=list[schemas.ContractorResponse],
)
def get_contractors(
    name: str | None = None,
    company_name: str | None = None,
    service_type: str | None = None,
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    query = (
        db.query(models.Contractor)
        .outerjoin(
            models.User,
            models.User.contractor_id == models.Contractor.id
        )
        .filter(
            or_(
                models.User.id.is_(None),
                models.User.status == "approved"
            )
        )
    )
    if name:
        query = query.filter(
            models.Contractor.name.ilike(f"%{name.strip()}%")
        )

    if company_name:
        query = query.filter(
            models.Contractor.company_name.ilike(
                f"%{company_name.strip()}%"
            )
        )

    if service_type:
        query = query.filter(
            models.Contractor.service_type.ilike(
                f"%{service_type.strip()}%"
            )
        )

    return query.order_by(models.Contractor.id.desc()).all()


@app.get(
    "/contractors/{contractor_id}",
    response_model=schemas.ContractorResponse,
)
def get_contractor(
    contractor_id: int,
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == contractor_id
    ).first()

    if not contractor:
        raise HTTPException(
            status_code=404,
            detail="Contractor not found",
        )

    return contractor



@app.patch(
    "/contractors/{contractor_id}",
    response_model=schemas.ContractorResponse,
)
def update_contractor(
    contractor_id: int,
    contractor_data: schemas.ContractorUpdate,
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == contractor_id
    ).first()

    if not contractor:
        raise HTTPException(
            status_code=404,
            detail="Contractor not found",
        )

    update_data = contractor_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No update data provided",
        )

    # Normalize and validate email before updating.
    if "email" in update_data:
        email = update_data["email"]

        if email is not None:
            email = str(email).strip().lower()

            # Check other contractor profiles.
            existing_contractor = db.query(models.Contractor).filter(
                func.lower(func.trim(models.Contractor.email)) == email,
                models.Contractor.id != contractor_id,
            ).first()

            if existing_contractor:
                raise HTTPException(
                    status_code=409,
                    detail="A contractor with this email already exists",
                )

            # Check user accounts, allowing this contractor's own linked account.
            existing_user = db.query(models.User).filter(
    func.lower(func.trim(models.User.email)) == email,
    or_(
        models.User.contractor_id.is_(None),
        models.User.contractor_id != contractor_id,
    ),
).first()

            if existing_user:
                raise HTTPException(
                    status_code=409,
                    detail="This email is already registered to another user account",
                )

            update_data["email"] = email

    for key, value in update_data.items():
        setattr(contractor, key, value)

    try:
        db.commit()
        db.refresh(contractor)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Contractor update conflicts with existing data",
        )

    except Exception:
        db.rollback()
        logger.exception("Contractor update failed")
        raise HTTPException(
            status_code=500,
            detail="Could not update contractor",
        )

    return contractor


@app.delete("/contractors/{contractor_id}")
def delete_contractor(
    contractor_id: int,
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == contractor_id
    ).first()
    if not contractor:
        raise HTTPException(status_code=404, detail="Contractor not found")

    documents = db.query(models.Document).filter(
        models.Document.contractor_id == contractor_id
    ).all()
    document_ids = [item.id for item in documents]
    storage_paths = [item.file_path for item in documents if item.file_path]
    linked_user = db.query(models.User).filter(
        models.User.contractor_id == contractor_id,
        models.User.role == "contractor",
    ).first()

    try:
        if document_ids:
            db.query(models.Notification).filter(
                models.Notification.document_id.in_(document_ids)
            ).delete(synchronize_session=False)
        if linked_user:
            db.query(models.Notification).filter(
                models.Notification.user_id == linked_user.id
            ).delete(synchronize_session=False)
            db.delete(linked_user)
        for document in documents:
            db.delete(document)
        db.delete(contractor)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Contractor deletion failed")
        raise HTTPException(status_code=500, detail="Could not delete contractor and related records")

    if storage_paths:
        try:
            supabase.storage.from_(STORAGE_BUCKET).remove(storage_paths)
        except Exception:
            logger.exception("Contractor deleted but Storage cleanup failed")

    return {
        "message": "Contractor and linked account deleted successfully",
        "deleted_documents": len(documents),
        "linked_account_deleted": linked_user is not None,
    }


# DOCUMENT UPLOAD
# --------------------------------------------------

@app.post(
    "/contractors/{contractor_id}/documents",
    response_model=schemas.DocumentResponse,
    status_code=201,
)
def upload_document(
    contractor_id: int,
    document_name: str = Form(
        ...,
        min_length=2,
        max_length=150,
    ),
    file: UploadFile = File(...),
    expiry_date: date | None = Form(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    document_name = document_name.strip()

    if len(document_name) < 2:
        raise HTTPException(
            status_code=422,
            detail="Document name must contain at least 2 characters",
        )

    if current_user.role == "contractor":
        if current_user.contractor_id != contractor_id:
            raise HTTPException(
                status_code=403,
                detail="You can only upload documents to your own profile",
            )
    elif current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == contractor_id
    ).first()

    if not contractor:
        raise HTTPException(
            status_code=404,
            detail="Contractor not found",
        )

    if not file.filename or Path(file.filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed",
        )

    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=400,
            detail="Invalid file type",
        )

    file_content = file.file.read(MAX_FILE_SIZE + 1)

    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size cannot exceed 10 MB",
        )

    if not file_content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file",
        )

    try:
        pdf_reader = PdfReader(BytesIO(file_content), strict=True)

        if len(pdf_reader.pages) == 0:
            raise HTTPException(
                status_code=400,
                detail="PDF must contain at least one page",
            )

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
        status_code=400,
        detail="Corrupted or invalid PDF file",
    )
    unique_filename = f"{uuid4().hex}.pdf"
    storage_uploaded = False

    try:
        # Upload PDF to private Supabase Storage.
        supabase.storage.from_(STORAGE_BUCKET).upload(
            path=unique_filename,
            file=file_content,
            file_options={
                "content-type": "application/pdf",
                "upsert": "false",
            },
        )
        storage_uploaded = True

        new_document = models.Document(
            contractor_id=contractor_id,
            document_name=document_name,
            file_name=unique_filename,
            file_path=unique_filename,
            upload_date=date.today(),
            expiry_date=expiry_date,
        )

        db.add(new_document)
        db.commit()
        db.refresh(new_document)

    except Exception:
        db.rollback()

        # Remove Storage object if database save fails.
        if storage_uploaded:
            try:
                supabase.storage.from_(STORAGE_BUCKET).remove(
                    [unique_filename]
                )
            except Exception:
                logger.exception(
                    "Could not remove incomplete Storage upload"
                )

        logger.exception("Document upload failed")

        raise HTTPException(
            status_code=500,
            detail="Could not save document",
        )

    return new_document


# --------------------------------------------------
# GET CONTRACTOR DOCUMENTS
# --------------------------------------------------

@app.get(
    "/contractors/{contractor_id}/documents",
    response_model=list[schemas.DocumentResponse],
)
def get_documents(
    contractor_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if current_user.role == "contractor":
        if current_user.contractor_id != contractor_id:
            raise HTTPException(
                status_code=403,
                detail="You can only view your own documents",
            )
    elif current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    contractor = db.query(models.Contractor).filter(
        models.Contractor.id == contractor_id
    ).first()

    if not contractor:
        raise HTTPException(
            status_code=404,
            detail="Contractor not found",
        )

    return db.query(models.Document).filter(
        models.Document.contractor_id == contractor_id
    ).order_by(
        models.Document.id.desc()
    ).all()


# --------------------------------------------------
# DOWNLOAD DOCUMENT
# --------------------------------------------------

@app.get("/documents/{document_id}/download")
def download_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    document = db.query(models.Document).filter(
        models.Document.id == document_id
    ).first()

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    if current_user.role == "contractor":
        if current_user.contractor_id != document.contractor_id:
            raise HTTPException(
                status_code=403,
                detail="You can only download your own documents",
            )
    elif current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    try:
        file_content = supabase.storage.from_(STORAGE_BUCKET).download(
            document.file_path
        )

        return Response(
            content=file_content,
            media_type="application/pdf",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="{document.file_name}"'
                )
            },
        )

    except Exception:
        logger.exception("Document download from Supabase failed")

        raise HTTPException(
            status_code=404,
            detail="File not found in Storage",
        )


# --------------------------------------------------
# DELETE DOCUMENT
# --------------------------------------------------


@app.delete("/documents/{document_id}")
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    document = db.query(models.Document).filter(
        models.Document.id == document_id
    ).first()

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    storage_path = document.file_path

    # First delete the database record.
    try:
        db.delete(document)
        db.commit()

    except Exception:
        db.rollback()
        logger.exception("Document database deletion failed")

        raise HTTPException(
            status_code=500,
            detail="Could not delete document record",
        )

    # Then remove the file from Supabase Storage.
    try:
        supabase.storage.from_(STORAGE_BUCKET).remove(
            [storage_path]
        )

    except Exception:
        logger.exception(
            "Document record deleted, but Storage cleanup failed: %s",
            storage_path,
        )

        return {
            "message": "Document record deleted; Storage cleanup pending"
        }

    return {"message": "Document deleted successfully"}

# --------------------------------------------------
# UPDATE DOCUMENT EXPIRY
# --------------------------------------------------

@app.patch("/documents/{document_id}/expiry")
def update_document_expiry(
    document_id: int,
    expiry_date: date,
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    document = db.query(models.Document).filter(
        models.Document.id == document_id
    ).first()

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    document.expiry_date = expiry_date

    try:
        db.commit()
        db.refresh(document)
    except Exception:
        db.rollback()
        logger.exception("Document expiry update failed")
        raise HTTPException(
            status_code=500,
            detail="Could not update expiry date",
        )

    return {
        "message": "Expiry date updated successfully",
        "document_id": document.id,
        "expiry_date": document.expiry_date,
    }


# --------------------------------------------------
# ADMIN DASHBOARD STATISTICS
# --------------------------------------------------

@app.get("/dashboard/stats")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    today = date.today()
    next_30_days = today + timedelta(days=30)

    total_contractors = (
        db.query(func.count(models.Contractor.id))
        .outerjoin(
            models.User,
            models.User.contractor_id == models.Contractor.id
        )
        .filter(
            or_(
                models.User.id.is_(None),
                models.User.status == "approved"
            )
        )
        .scalar() or 0
    )

    stats = db.query(
        func.count(models.Document.id).label("total_documents"),

        func.coalesce(
            func.sum(
                case(
                    (
                        models.Document.expiry_date < today,
                        1,
                    ),
                    else_=0,
                )
            ),
            0,
        ).label("expired_documents"),

        func.coalesce(
            func.sum(
                case(
                    (
                        models.Document.expiry_date.between(
                            today, next_30_days
                        ),
                        1,
                    ),
                    else_=0,
                )
            ),
            0,
        ).label("expiring_soon"),

        func.coalesce(
            func.sum(
                case(
                    (
                        models.Document.expiry_date > next_30_days,
                        1,
                    ),
                    else_=0,
                )
            ),
            0,
        ).label("valid_documents"),
    ).one()

    return {
        "total_contractors": total_contractors,
        "total_documents": stats.total_documents,
        "expiring_soon": stats.expiring_soon,
        "valid_documents": stats.valid_documents,
        "expired_documents": stats.expired_documents,
    }


# --------------------------------------------------
# RECENT CONTRACTORS
# --------------------------------------------------

@app.get(
    "/dashboard/recent-contractors",
    response_model=list[schemas.ContractorResponse],
)
def get_recent_contractors(
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    return (
        db.query(models.Contractor)
        .outerjoin(
            models.User,
            models.User.contractor_id == models.Contractor.id
        )
        .filter(
            or_(
                models.User.id.is_(None),
                models.User.status == "approved"
            )
        )
        .order_by(
            models.Contractor.id.desc()
        )
        .limit(5)
        .all()
    )


# --------------------------------------------------
# RECENT DOCUMENTS
# --------------------------------------------------

@app.get("/dashboard/recent-documents")
def get_recent_documents(
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    results = db.query(
        models.Document,
        models.Contractor.name,
    ).join(
        models.Contractor,
        models.Document.contractor_id == models.Contractor.id,
    ).order_by(
        models.Document.upload_date.desc(),
        models.Document.id.desc(),
    ).limit(5).all()

    return [
        {
            "id": document.id,
            "document_name": document.document_name,
            "contractor_name": contractor_name,
            "upload_date": document.upload_date,
            "expiry_date": document.expiry_date,
        }
        for document, contractor_name in results
    ]


# --------------------------------------------------
# ALL DOCUMENTS
# --------------------------------------------------

@app.get("/documents")
def get_all_documents(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    query = db.query(
        models.Document,
        models.Contractor.name,
        models.Contractor.company_name,
    ).join(
        models.Contractor,
        models.Document.contractor_id == models.Contractor.id,
    )

    if current_user.role == "contractor":
        if not current_user.contractor_id:
            raise HTTPException(
                status_code=403,
                detail="Contractor profile not linked to account",
            )

        query = query.filter(
            models.Document.contractor_id == current_user.contractor_id
        )

    elif current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    results = query.order_by(
        models.Document.id.desc()
    ).all()

    return [
        {
            "id": document.id,
            "contractor_id": document.contractor_id,
            "contractor_name": contractor_name,
            "company_name": company_name,
            "document_name": document.document_name,
            "file_name": document.file_name,
            "upload_date": document.upload_date,
            "expiry_date": document.expiry_date,
        }
        for document, contractor_name, company_name in results
    ]


# --------------------------------------------------
# DOCUMENT EXPIRY STATUS
# --------------------------------------------------

@app.get("/documents/expiry-status")
def get_expiry_status(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    today = date.today()
    next_30_days = today + timedelta(days=30)

    query = db.query(
        models.Document,
        models.Contractor.name,
        models.Contractor.company_name,
    ).join(
        models.Contractor,
        models.Document.contractor_id == models.Contractor.id,
    ).filter(
        models.Document.expiry_date.isnot(None)
    )

    if current_user.role == "contractor":
        if not current_user.contractor_id:
            raise HTTPException(
                status_code=403,
                detail="Contractor profile not linked to account",
            )

        query = query.filter(
            models.Document.contractor_id == current_user.contractor_id
        )

    elif current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    results = query.order_by(
        models.Document.expiry_date.asc()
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
            "expiry_date": document.expiry_date,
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
        "valid": valid,
    }
