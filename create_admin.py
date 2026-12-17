"""
CyberLearn - Protected First Admin Bootstrap Script
---------------------------------------------------
Creates an authorized administrator record in PostgreSQL (`admins` table) using
environment variables (`ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME`) or an
interactive terminal prompt.

Security Rules:
- Never hardcode admin passwords in Python, HTML, or JavaScript.
- Never expose public admin registration.
- Password is stored strictly as a salted Werkzeug hash (`scrypt`).

Usage (PowerShell):
    $env:ADMIN_EMAIL="admin@yourdomain.edu"
    $env:ADMIN_PASSWORD="StrongPassword123!"
    python create_admin.py
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import getpass
import os
import re
import sys

from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from app import app
from models import Admin, db


EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
WEAK_PLACEHOLDERS = {
    "replace-with-strong-admin-password",
    "admin123",
    "password",
    "password123",
    "12345678",
}


def validate_admin_password(password: str) -> str | None:
    """Enforce strong admin password complexity."""
    if not password or len(password) < 10:
        return "Admin password must be at least 10 characters long."
    if password.lower() in WEAK_PLACEHOLDERS or "replace-with" in password.lower():
        return "Please choose a real, strong admin password (do not use placeholder text)."
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        return "Admin password must contain both letters and numbers."
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or update a CyberLearn Admin account in PostgreSQL.")
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="Update the password if the admin email already exists.",
    )
    args = parser.parse_args()

    if not app.config.get("DATABASE_CONFIGURED"):
        print("[ERROR] DATABASE_URL is not configured in .env.")
        raise SystemExit(1)

    full_name = (os.getenv("ADMIN_NAME") or "CyberLearn Administrator").strip()
    email = (os.getenv("ADMIN_EMAIL") or "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD") or ""

    if not email and sys.stdin.isatty():
        email = input("Admin Email: ").strip().lower()
        full_name = input(f"Admin Full Name [{full_name}]: ").strip() or full_name
    if not password and sys.stdin.isatty():
        password = getpass.getpass("Admin Password (min 10 chars, letters + numbers): ")
        confirm_pw = getpass.getpass("Confirm Admin Password: ")
        if password != confirm_pw:
            print("[ERROR] Passwords do not match. Please try again.")
            raise SystemExit(1)

    if not email or not EMAIL_REGEX.match(email):
        print("[ERROR] Valid ADMIN_EMAIL is required.")
        raise SystemExit(1)

    pw_error = validate_admin_password(password)
    if pw_error:
        print(f"[ERROR] {pw_error}")
        raise SystemExit(1)

    with app.app_context():
        try:
            db.create_all()
            existing = Admin.query.filter(func.lower(Admin.email) == email).first()
            if existing is not None:
                if not args.reset_password:
                    print(f"[INFO] Admin account '{email}' already exists (id={existing.id}). Use --reset-password to rotate password.")
                    return
                existing.full_name = full_name
                existing.set_password(password)
                existing.is_active = True
                existing.updated_at = datetime.now(timezone.utc)
                db.session.commit()
                print(f"[OK] Updated password for admin '{email}' (id={existing.id}).")
                return

            admin = Admin(
                full_name=full_name,
                email=email,
                role="super_admin",
                is_active=True,
            )
            admin.set_password(password)
            db.session.add(admin)
            db.session.commit()
            print(f"[OK] Created authorized CyberLearn Admin account: {email} (id={admin.id}).")
        except SQLAlchemyError as exc:
            db.session.rollback()
            print(f"[ERROR] Database failure while creating admin: {exc.__class__.__name__}")
            raise SystemExit(1)


if __name__ == "__main__":
    main()
