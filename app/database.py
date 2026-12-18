
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker


# Project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Load the project .env before reading DATABASE_URL. This module is
# imported (via models) before security.py runs its own load_dotenv(),
# so without this, a local run that keeps DATABASE_URL only in .env
# fails at startup. On Render, real environment variables are already
# set and take precedence (load_dotenv does not override them).
load_dotenv(BASE_DIR / ".env")

# Local SQLite database (default)
DATABASE_PATH = BASE_DIR / "vendorvault.db"

DEFAULT_DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"

# Use environment database URL when provided
_database_url_env = os.getenv("DATABASE_URL")
if not _database_url_env and os.getenv("ALLOW_LOCAL_SQLITE") != "1":
    # Fail closed like SECRET_KEY: silently using an ephemeral local
    # SQLite file in production would look healthy while losing data.
    raise RuntimeError(
        "DATABASE_URL is missing. Set it, or set ALLOW_LOCAL_SQLITE=1 "
        "for local development only."
    )
DATABASE_URL = _database_url_env or DEFAULT_DATABASE_URL

# Normalize PostgreSQL URLs supplied by hosting providers
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgres://",
        "postgresql://",
        1
    )

# Create database engine
if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False}
    )
else:
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=1800,
    )


# Enable foreign keys only for SQLite
if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


# Create database sessions
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    # Objects stay usable after commit, so endpoints don't need a
    # refresh that could fail after the change already persisted.
    expire_on_commit=False,
    bind=engine
)


# Base class for database models
Base = declarative_base()


# Database connection dependency
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
