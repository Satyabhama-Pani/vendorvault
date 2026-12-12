
from getpass import getpass
from sqlalchemy.orm import Session
from . import models
from .database import engine
from .security import hash_password


def create_admin():
    email = input("Admin email: ").strip().lower()
    password = getpass("Admin password: ")
    confirm_password = getpass("Confirm password: ")

    if password != confirm_password:
        print("Passwords do not match.")
        return

    if len(password) < 8:
        print("Password must be at least 8 characters.")
        return

    with Session(engine) as db:
        existing_user = db.query(models.User).filter(
            models.User.email == email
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


if __name__ == "__main__":
    create_admin()
