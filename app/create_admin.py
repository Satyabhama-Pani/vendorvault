from getpass import getpass

from pydantic import TypeAdapter, EmailStr, ValidationError
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import models
from .database import engine
from .security import hash_password


email_validator = TypeAdapter(EmailStr)


def create_admin():
    email = input("Admin email: ").strip().lower()

    try:
        email = str(email_validator.validate_python(email)).lower()
    except ValidationError:
        print("Please enter a valid email address.")
        return

    if len(email) > 150:
        print("Email must be at most 150 characters.")
        return

    password = getpass("Admin password: ")
    confirm_password = getpass("Confirm password: ")

    if password != confirm_password:
        print("Passwords do not match.")
        return

    if len(password) < 8 or len(password) > 128:
        print("Password must be between 8 and 128 characters.")
        return

    try:
        with Session(engine) as db:
            existing_user = db.query(models.User).filter(
                func.lower(func.trim(models.User.email)) == email
            ).first()

            if existing_user:
                print("This email is already registered.")
                return

            admin = models.User(
                email=email,
                hashed_password=hash_password(password),
                role="admin",
                status="approved",
                contractor_id=None
            )

            db.add(admin)
            db.commit()

            print("Admin account created successfully.")

    except SQLAlchemyError:
        print("Database error: Admin account could not be created.")


if __name__ == "__main__":
    create_admin()