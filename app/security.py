
import os
import jwt

from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from jwt.exceptions import InvalidTokenError

load_dotenv()

# Password hashing
password_hash = PasswordHash.recommended()

# JWT configuration
SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing from .env file")

if len(SECRET_KEY) < 32:
    raise RuntimeError(
        "SECRET_KEY must contain at least 32 characters."
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30


# Password hashing
def hash_password(password: str) -> str:
    if not isinstance(password, str) or not password:
        raise ValueError("Password must be a non-empty string.")

    return password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not isinstance(plain_password, str):
        return False

    if not isinstance(hashed_password, str) or not hashed_password:
        return False

    try:
        return password_hash.verify(plain_password, hashed_password)

    except (UnknownHashError, ValueError):
        return False


# Create JWT access token
def create_access_token(data: dict) -> str:
    if not isinstance(data, dict):
        raise ValueError("Token data must be a dictionary.")

    user_id = data.get("sub")
    role = data.get("role")

    if not user_id or role not in ("admin", "contractor"):
        raise ValueError("Invalid JWT payload.")

    to_encode = data.copy()

    now = datetime.now(timezone.utc)
    expire = now + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    to_encode.update({
        "iat": now,
        "exp": expire,
    })

    return jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


# Verify JWT access token
def verify_access_token(token: str):
    if not isinstance(token, str) or not token:
        return None

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={
                "require": ["sub", "role", "iat", "exp"]
            }
        )

        if not payload.get("sub"):
            return None

        if payload.get("role") not in ("admin", "contractor"):
            return None

        if not isinstance(payload.get("iat"), int):
            return None

        return payload

    except InvalidTokenError:
        return None


# Short-lived registration proof used only to check approval status.
REGISTRATION_STATUS_TOKEN_EXPIRE_HOURS = 24


def create_registration_status_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "purpose": "registration_status",
        "iat": now,
        "exp": now + timedelta(hours=REGISTRATION_STATUS_TOKEN_EXPIRE_HOURS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def verify_registration_status_token(token: str):
    if not isinstance(token, str) or not token:
        return None

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "purpose", "iat", "exp"]},
        )
        if payload.get("purpose") != "registration_status":
            return None
        if not isinstance(payload.get("iat"), int):
            return None
        return payload
    except InvalidTokenError:
        return None
