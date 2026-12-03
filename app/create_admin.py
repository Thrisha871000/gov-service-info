import argparse
import getpass
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db import SessionLocal
from app.models import StaffUser
from app.services.auth import normalise_email


def create_admin(db: Session, email: str, full_name: str, password: str) -> StaffUser:
    email = normalise_email(email)
    if "@" not in email or len(email) > 254:
        raise ValueError("Please enter a valid email address.")
    if not full_name.strip():
        raise ValueError("Please enter a name.")
    if db.scalar(select(StaffUser).where(StaffUser.email == email)) is not None:
        raise ValueError("An account with this email already exists.")

    user = StaffUser(
        email=email,
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        role="admin",
        department_id=None,
        must_change_password=False,
    )
    db.add(user)
    db.commit()
    return user


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an admin account.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    args = parser.parse_args()

    password = getpass.getpass("Password (10 to 128 characters): ")
    repeated = getpass.getpass("Repeat the password: ")
    if password != repeated:
        sys.exit("The passwords do not match.")

    try:
        with SessionLocal() as db:
            user = create_admin(db, args.email, args.name, password)
    except ValueError as error:
        sys.exit(str(error))
    print(f"Admin account created for {user.email}.")


if __name__ == "__main__":
    main()
