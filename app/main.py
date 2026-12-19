
import os

from fastapi.responses import Response
import logging
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from fastapi.responses import JSONResponse

from fastapi import (
    FastAPI,
    Depends,
    Header,
    HTTPException,
    Query,
    UploadFile,
    File,
    Form,
    Request,
)
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from sqlalchemy import func, case, or_, text
from fastapi.exceptions import RequestValidationError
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

# Supabase Storage
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY")

_supabase_client = None


def get_supabase():
    """Return the Supabase client, creating it on first use.

    Storage is only needed for document upload/download/delete, so the
    rest of the API (and local development/tests) must still run when
    Supabase is not configured. Raises 503 instead of crashing at import.
    """
    global _supabase_client
    if _supabase_client is None:
        if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
            raise HTTPException(
                status_code=503,
                detail="Document storage is not configured on the server",
            )
        from supabase import create_client

        _supabase_client = create_client(SUPABASE_URL, SUPABASE_SECRET_KEY)
    return _supabase_client


def india_today() -> date:
    """Business date in India, regardless of the server's timezone."""
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()

STORAGE_BUCKET = "uploads"

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_LOGIN_ATTEMPTS = 5
LOGIN_BLOCK_SECONDS = 15 * 60

# Basic in-memory login protection.
# Production deployment should use Redis or a reverse-proxy rate limiter.
login_attempts = defaultdict(list)
login_blocked_until = {}
# Same limits as login, for change-password current-password checks.
change_password_attempts = defaultdict(list)
change_password_blocked_until = {}
_DUMMY_PASSWORD_HASH = hash_password("vendorvault-dummy-password-for-timing")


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


_docs_enabled = os.getenv("ENABLE_API_DOCS") == "1"
app = FastAPI(
    title="VendorVault",
    description="Contractor document management system",
    version="0.3.0",
    # API docs enumerate every endpoint; off unless explicitly enabled.
    docs_url="/docs" if _docs_enabled else None,
    redoc_url="/redoc" if _docs_enabled else None,
    openapi_url="/openapi.json" if _docs_enabled else None,
)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    # Never echo submitted input (e.g. passwords) back in 422 bodies.
    errors = [
        {"loc": list(error.get("loc", [])), "msg": error.get("msg", ""),
         "type": error.get("type", "")}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(
        status_code=500, content={"detail": "Internal server error"}
    )

def _generate_expiry_reminders(db: Session) -> int:
    """Create due in-app expiry reminders; returns how many were
    created. Idempotent (one per recipient/document/stage) with
    catch-up, so it is safe to run automatically on every
    notification load as well as from the manual button."""
    today = india_today()
    reminder_days = [30, 15, 7, 1, 0]
    # Catch-up: any document expiring within 30 days gets the
    # smallest reminder stage that is still >= days left, so a
    # missed day doesn't lose the reminder forever.
    # Column-only queries: this runs on every notification load,
    # so avoid hydrating full ORM objects.
    documents = db.query(
        models.Document.id,
        models.Document.contractor_id,
        models.Document.document_name,
        models.Document.expiry_date,
    ).filter(
        models.Document.expiry_date.between(
            today, today + timedelta(days=max(reminder_days))
        )
    ).all()

    if not documents:
        return 0

    admin_ids = [
        row.id for row in db.query(models.User.id).filter(
            models.User.role == "admin",
            models.User.status == "approved",
        ).all()
    ]

    contractor_user_ids = {
        row.contractor_id: row.id
        for row in db.query(
            models.User.id, models.User.contractor_id
        ).filter(
            models.User.role == "contractor",
            models.User.status == "approved",
            models.User.contractor_id.in_(
                {document.contractor_id for document in documents}
            ),
        ).all()
    }

    existing_keys = {
        (row.user_id, row.document_id, row.reminder_days)
        for row in db.query(
            models.Notification.user_id,
            models.Notification.document_id,
            models.Notification.reminder_days,
        ).filter(
            models.Notification.document_id.in_(
                [document.id for document in documents]
            )
        ).all()
    }

    created_count = 0

    for document in documents:
        days_left = (document.expiry_date - today).days
        stage = min(
            (days for days in reminder_days if days >= days_left),
            default=None,
        )
        if stage is None:
            continue

        recipient_ids = []
        contractor_user_id = contractor_user_ids.get(
            document.contractor_id
        )
        if contractor_user_id:
            recipient_ids.append(contractor_user_id)
        recipient_ids.extend(admin_ids)

        for recipient_id in recipient_ids:

            key = (recipient_id, document.id, stage)
            if key in existing_keys:
                continue
            existing_keys.add(key)

            if days_left == 0:
                title = "Document expires today"
                message = (
                    f"{document.document_name} expires today."
                )
            elif days_left == 1:
                title = "Document expires tomorrow"
                message = (
                    f"{document.document_name} will expire tomorrow."
                )
            else:
                title = f"Document expires in {days_left} days"
                message = (
                    f"{document.document_name} will expire "
                    f"in {days_left} days."
                )

            notification = models.Notification(
                user_id=recipient_id,
                document_id=document.id,
                reminder_days=stage,
                title=title,
                message=message,
            )

            db.add(notification)
            created_count += 1

    # Only commit when something was created: an unconditional
    # commit is a needless round-trip to the remote database on
    # every notification load.
    if created_count:
        db.commit()
    else:
        db.rollback()
    return created_count


@app.post("/notifications/generate-reminders")
def generate_expiry_reminders(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_admin),
):
    # Manual refresh; reminders also generate automatically
    # whenever notifications are loaded (see GET /notifications).
    try:
        created_count = _generate_expiry_reminders(db)
    except Exception:
        db.rollback()
        logger.exception("Expiry reminder generation failed")
        raise HTTPException(
            status_code=500,
            detail="Could not generate expiry reminders",
        )

    return {
        "message": "Expiry reminders generated successfully",
        "created_count": created_count,
    }


@app.get("/notifications")
def get_notifications(
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0, le=100000),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # Automatic in-app reminders: generate any due reminders
    # before listing, so no manual button press is needed.
    # Idempotent; a generation failure must not hide existing
    # notifications, so log and continue.
    try:
        _generate_expiry_reminders(db)
    except Exception:
        db.rollback()
        logger.exception("Automatic reminder generation failed")

    notifications = (
        db.query(models.Notification)
        .filter(
            models.Notification.user_id == current_user.id
        )
        .order_by(
            models.Notification.created_at.desc(),
            models.Notification.id.desc(),
        )
        .offset(offset)
        .limit(limit)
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
            "created_at": n.created_at.replace(tzinfo=timezone.utc).isoformat()
            if n.created_at else None,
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

allowed_origins = []
for _origin in FRONTEND_ORIGINS.split(","):
    _origin = _origin.strip().rstrip("/")
    if not _origin:
        continue
    # Never allow "*" on an authenticated API: it would let any website
    # call the API with a visitor's bearer token if one leaks into JS.
    if _origin == "*" or not _origin.startswith(("http://", "https://")):
        logger.warning("Ignoring unsafe FRONTEND_ORIGINS entry: %r", _origin)
        continue
    allowed_origins.append(_origin)

# Compress JSON list responses (documents/contractors) on slow links,
# but never PDF downloads (already compressed; gzip would waste CPU
# and strip Content-Length).
class JsonGZipMiddleware(GZipMiddleware):
    async def __call__(self, scope, receive, send):
        if scope.get("path", "").endswith("/download"):
            await self.app(scope, receive, send)
        else:
            await super().__call__(scope, receive, send)


app.add_middleware(JsonGZipMiddleware, minimum_size=1024, compresslevel=6)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Registration-Status-Token"],
)

# --------------------------------------------------
# REQUEST SIZE CHECK
# --------------------------------------------------

@app.middleware("http")
async def check_upload_request_size(request: Request, call_next):
    content_length = request.headers.get("content-length")

    if content_length:
        try:
            request_size = int(content_length)
        except ValueError:
            return JSONResponse(
                status_code=400,
                content={"detail": "Invalid Content-Length"},
            )

        is_upload = (
            request.method == "POST"
            and request.url.path.endswith("/documents")
        )
        # Uploads: 10 MB file + multipart overhead. Everything else
        # is small JSON; cap it so bodies can't be used to fill memory.
        limit = MAX_FILE_SIZE + (1024 * 1024) if is_upload else 64 * 1024

        if request_size > limit:
            return JSONResponse(
                status_code=413,
                content={"detail": "Request is too large"},
            )

    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
    )
    # API responses contain personal data / tokens: never cache them.
    if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


# --------------------------------------------------
# BASIC ROUTES
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to VendorVault!",
        "status": "running",
    }


@app.get("/wake")
def wake():
    """Lightweight wake-up ping (no database) so a sleeping free-tier
    instance starts while the user is still typing on login/register."""
    return {"status": "ok"}


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Liveness + database reachability (use as Render health check)."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Health check: database unreachable")
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "database": "unreachable"},
        )
    return {"status": "healthy", "database": "ok", "version": app.version}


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
    today = india_today()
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

        func.coalesce(
            func.sum(
                case(
                    (models.Document.expiry_date.is_(None), 1),
                    else_=0,
                )
            ),
            0,
        ).label("no_expiry_documents"),
    ).filter(
        models.Document.contractor_id == current_user.contractor_id
    ).one()

    return {
        "total_documents": stats.total_documents,
        "expiring_soon": stats.expiring_soon,
        "valid_documents": stats.valid_documents,
        "expired_documents": stats.expired_documents,
        # Documents with no expiry date are in the total but in no
        # expiry bucket; report them so the numbers reconcile.
        "no_expiry_documents": stats.no_expiry_documents,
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

register_attempts = defaultdict(list)
MAX_REGISTER_ATTEMPTS_PER_HOUR = 5


@app.post("/register", status_code=201)
def register_contractor(
    user_data: schemas.UserRegister,
    request: Request,
    db: Session = Depends(get_db),
):
    # Public endpoint: cap account-creation spam per IP.
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    attempts = register_attempts[client_ip]
    attempts[:] = [t for t in attempts if now - t < 3600]
    if len(attempts) >= MAX_REGISTER_ATTEMPTS_PER_HOUR:
        raise HTTPException(
            status_code=429,
            detail="Too many registration attempts. Please try again later.",
        )
    attempts.append(now)

    email = str(user_data.email).strip().lower()

    existing_user = db.query(models.User).filter(
        func.lower(func.trim(models.User.email)) == email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered",
        )

    existing_contractor = db.query(models.Contractor).filter(
        func.lower(func.trim(models.Contractor.email)) == email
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
def get_registration_status(
    token: str | None = None,
    x_registration_status_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    # Prefer the header: query strings end up in server/proxy logs.
    # The ?token= form is kept only so older deployed frontends keep working.
    payload = verify_registration_status_token(
        x_registration_status_token or token or ""
    )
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

    # Never mint an access token from the status token: it is a
    # reusable 24h proof, so returning tokens would make it a
    # passwordless login link. The user signs in normally.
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

    # Bound memory use of the in-process attempt tracker.
    if len(login_attempts) > 10000:
        for stale_key in [
            key
            for key, stamps in login_attempts.items()
            if not stamps or current_time - stamps[-1] >= LOGIN_BLOCK_SECONDS
        ]:
            login_attempts.pop(stale_key, None)
            login_blocked_until.pop(stale_key, None)

    user = db.query(models.User).filter(
        func.lower(func.trim(models.User.email)) == email
    ).first()

    # Verify against a dummy hash when the user does not exist so the
    # response time does not reveal whether an email is registered.
    password_ok = verify_password(
        user_data.password,
        user.hashed_password if user else _DUMMY_PASSWORD_HASH,
    )

    if not user or not password_ok:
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
# CHANGE PASSWORD (signed-in user, own account only)
# No password-reset flow: an admin setting a contractor's
# password would know it and break account integrity.
# --------------------------------------------------

@app.post("/me/change-password")
def change_my_password(
    password_data: schemas.ChangePassword,
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:user:{current_user.id}"
    current_time = time.monotonic()

    blocked_until = change_password_blocked_until.get(rate_key)
    if blocked_until and current_time < blocked_until:
        raise HTTPException(
            status_code=429,
            detail="Too many attempts. Please try again later.",
        )
    if blocked_until and current_time >= blocked_until:
        change_password_blocked_until.pop(rate_key, None)
        change_password_attempts.pop(rate_key, None)

    # Bound memory use of the in-process attempt tracker.
    if len(change_password_attempts) > 10000:
        for stale_key in [
            key
            for key, stamps in change_password_attempts.items()
            if not stamps or current_time - stamps[-1] >= LOGIN_BLOCK_SECONDS
        ]:
            change_password_attempts.pop(stale_key, None)
            change_password_blocked_until.pop(stale_key, None)

    if not verify_password(
        password_data.current_password, current_user.hashed_password
    ):
        attempts = change_password_attempts[rate_key]
        attempts[:] = [
            attempt
            for attempt in attempts
            if current_time - attempt < LOGIN_BLOCK_SECONDS
        ]
        attempts.append(current_time)
        if len(attempts) >= MAX_LOGIN_ATTEMPTS:
            change_password_blocked_until[rate_key] = (
                current_time + LOGIN_BLOCK_SECONDS
            )
        # 400, not 401: the session is valid, only the re-check
        # failed, and the frontend treats 401 as session expiry.
        raise HTTPException(
            status_code=400,
            detail="Current password is incorrect.",
        )

    if password_data.new_password == password_data.current_password:
        raise HTTPException(
            status_code=400,
            detail="New password must be different from your current password.",
        )

    current_user.hashed_password = hash_password(password_data.new_password)
    try:
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Password change failed for user id %s", current_user.id)
        raise HTTPException(
            status_code=500,
            detail="Could not change password. Please try again.",
        )

    change_password_attempts.pop(rate_key, None)
    change_password_blocked_until.pop(rate_key, None)
    # Also clear any login lockout for this account's email.
    login_attempts.pop(f"{client_ip}:{current_user.email.strip().lower()}", None)
    login_blocked_until.pop(
        f"{client_ip}:{current_user.email.strip().lower()}", None
    )

    return {"message": "Password changed successfully."}


# --------------------------------------------------
# ADMIN: PENDING CONTRACTORS
# --------------------------------------------------

@app.get("/admin/pending-contractors")
def get_pending_contractors(
    response: Response,
    limit: int = Query(500, ge=1, le=1000),
    offset: int = Query(0, ge=0, le=100000),
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(get_current_admin),
):
    # Build the query first, then count it and fetch one page.
    # (This was named "results" before, but the count line below
    # used "query", so Python raised NameError and the endpoint
    # returned 500 -- admins could not load pending approvals.)
    query = db.query(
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
    )
    response.headers["X-Total-Count"] = str(query.count())
    results = query.offset(offset).limit(limit).all()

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
            func.lower(func.trim(models.Contractor.email)) == email
        ).first()

        if existing_contractor:
            raise HTTPException(
                status_code=409,
                detail="A contractor with this email already exists",
            )

        # Check existing user accounts.
        existing_user = db.query(models.User).filter(
            func.lower(func.trim(models.User.email)) == email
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
    name: str | None = Query(default=None, max_length=100),
    company_name: str | None = Query(default=None, max_length=100),
    service_type: str | None = Query(default=None, max_length=100),
    limit: int = Query(500, ge=1, le=1000),
    offset: int = Query(0, ge=0, le=100000),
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
    def like_pattern(term):
        escaped = (
            term.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        return f"%{escaped}%" if escaped else None

    for term, column in (
        (name, models.Contractor.name),
        (company_name, models.Contractor.company_name),
        (service_type, models.Contractor.service_type),
    ):
        if term:
            pattern = like_pattern(term)
            if pattern:
                query = query.filter(column.ilike(pattern, escape="\\"))

    return (
        query.order_by(models.Contractor.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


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
            get_supabase().storage.from_(STORAGE_BUCKET).remove(storage_paths)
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

        if pdf_reader.is_encrypted:
            raise HTTPException(
                status_code=400,
                detail="Password-protected PDFs are not allowed",
            )

        page_count = len(pdf_reader.pages)

        if page_count > 500:
            raise HTTPException(
                status_code=400,
                detail="PDF must not contain more than 500 pages",
            )

        if page_count == 0:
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
    committed = False

    try:
        # Upload PDF to private Supabase Storage.
        get_supabase().storage.from_(STORAGE_BUCKET).upload(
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
            upload_date=india_today(),
            expiry_date=expiry_date,
        )

        db.add(new_document)
        db.commit()
        committed = True

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()

        # Remove Storage object only if the database save failed;
        # never delete the file for a committed document row.
        if storage_uploaded and not committed:
            try:
                get_supabase().storage.from_(STORAGE_BUCKET).remove(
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
    response: Response,
    limit: int = Query(1000, ge=1, le=1000),
    offset: int = Query(0, ge=0, le=100000),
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

    query = db.query(models.Document).filter(
        models.Document.contractor_id == contractor_id
    )
    response.headers["X-Total-Count"] = str(query.count())
    return query.order_by(
        models.Document.id.desc()
    ).offset(offset).limit(limit).all()


# --------------------------------------------------
# DOWNLOAD DOCUMENT
# --------------------------------------------------

@app.get("/documents/{document_id}/download")
def download_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if current_user.role not in ("admin", "contractor"):
        raise HTTPException(status_code=403, detail="Access denied")

    query = db.query(models.Document).filter(
        models.Document.id == document_id
    )
    if current_user.role == "contractor":
        # Scope the query so other contractors' document IDs are
        # indistinguishable from non-existent ones (uniform 404).
        query = query.filter(
            models.Document.contractor_id == current_user.contractor_id
        )
    document = query.first()

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    try:
        file_content = get_supabase().storage.from_(STORAGE_BUCKET).download(
            document.file_path
        )

        return Response(
            content=file_content,
            media_type="application/pdf",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="{document.file_name}"'
                ),
                "Content-Length": str(len(file_content)),
                "X-Content-Type-Options": "nosniff",
            },
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("Document download from Supabase failed")

        # Storage failure is not "file gone": surface it as 502 so
        # outages are distinguishable from missing files.
        raise HTTPException(
            status_code=502,
            detail="File storage is temporarily unavailable",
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

    # Delete notifications referencing the document first, otherwise
    # the foreign key blocks deletion of any document that ever
    # generated an expiry reminder.
    try:
        db.query(models.Notification).filter(
            models.Notification.document_id == document.id
        ).delete(synchronize_session=False)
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
        get_supabase().storage.from_(STORAGE_BUCKET).remove(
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
        # Old reminders were for the old date; clearing them lets
        # fresh reminders generate for the new expiry date.
        db.query(models.Notification).filter(
            models.Notification.document_id == document.id
        ).delete(synchronize_session=False)
        db.commit()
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
    today = india_today()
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

        func.coalesce(
            func.sum(
                case(
                    (models.Document.expiry_date.is_(None), 1),
                    else_=0,
                )
            ),
            0,
        ).label("no_expiry_documents"),
    ).join(
        models.Contractor,
        models.Contractor.id == models.Document.contractor_id,
    ).outerjoin(
        models.User,
        models.User.contractor_id == models.Contractor.id,
    ).filter(
        # Match total_contractors scope: documents of pending or
        # rejected registrations are not counted until approved.
        or_(
            models.User.id.is_(None),
            models.User.status == "approved",
        )
    ).one()

    return {
        "total_contractors": total_contractors,
        "total_documents": stats.total_documents,
        "expiring_soon": stats.expiring_soon,
        "valid_documents": stats.valid_documents,
        "expired_documents": stats.expired_documents,
        "no_expiry_documents": stats.no_expiry_documents,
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
    response: Response,
    limit: int = Query(1000, ge=1, le=1000),
    offset: int = Query(0, ge=0, le=100000),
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

    response.headers["X-Total-Count"] = str(query.count())
    results = query.order_by(
        models.Document.id.desc()
    ).offset(offset).limit(limit).all()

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
    response: Response,
    limit: int = Query(1000, ge=1, le=1000),
    offset: int = Query(0, ge=0, le=100000),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    today = india_today()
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

    response.headers["X-Total-Count"] = str(query.count())
    results = query.order_by(
        models.Document.expiry_date.asc(),
        models.Document.id.asc(),
    ).offset(offset).limit(limit).all()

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
