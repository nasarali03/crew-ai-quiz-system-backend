import os
import secrets
from datetime import datetime, timezone
from typing import Optional

from passlib.context import CryptContext

from app.models.schemas import AdminCreate, AdminResponse
from app.services.database_service import DatabaseService

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Older builds gave every Google sign-up this password. Never accept it.
LEGACY_GOOGLE_PASSWORD = "google_oauth_user"


def is_super_admin(email: str) -> bool:
    """Super admins are listed in SUPER_ADMIN_EMAILS. Empty list: nobody."""
    listed = {e.strip().lower() for e in os.getenv("SUPER_ADMIN_EMAILS", "").split(",")}
    return bool(email) and email.lower() in listed - {""}


def sign_in_problem(admin: dict) -> Optional[str]:
    """Why this account may not use the app, or None if it may."""
    if not admin["email_verified_at"]:
        return "Verify your email before signing in"
    if is_super_admin(admin["email"]):
        return None
    if admin["status"] == "pending":
        return "Your account is waiting for approval"
    if admin["status"] != "approved":
        return "Your account was not approved"
    return None


def to_response(admin: dict) -> AdminResponse:
    super_admin = is_super_admin(admin["email"])
    return AdminResponse(
        id=admin["id"],
        email=admin["email"],
        name=admin["name"],
        created_at=admin["created_at"],
        status="approved" if super_admin else admin["status"],
        email_verified=bool(admin["email_verified_at"]),
        is_super_admin=super_admin,
    )


class AuthService:
    def __init__(self, db):
        self.db = db
        self.database_service = DatabaseService(db)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        if plain_password == LEGACY_GOOGLE_PASSWORD:
            return False
        try:
            return pwd_context.verify(plain_password, hashed_password)
        except Exception:
            # The seeded default API admin has a deliberately invalid password hash.
            return False

    async def register(self, data: AdminCreate) -> dict:
        """Create a pending account. An unverified one can be claimed again."""
        existing = await self.database_service.get_admin_by_email(data.email)
        if existing and existing["email_verified_at"]:
            raise ValueError("Admin with this email already exists")

        values = {"name": data.name, "password": pwd_context.hash(data.password)}
        if existing:
            return await self.database_service.update_admin(existing["id"], values)
        return await self.database_service.create_admin({**values, "email": data.email.lower()})

    async def google_account(self, email: str, name: str) -> dict:
        """Find or create the account for an email Google has verified."""
        admin = await self.database_service.get_admin_by_email(email)
        if admin and admin["email_verified_at"]:
            return admin

        # Any password set before verification may be a stranger's: replace it.
        values = {
            "password": pwd_context.hash(secrets.token_urlsafe(32)),
            "email_verified_at": datetime.now(timezone.utc),
        }
        if not admin:
            admin = await self.database_service.create_admin({"email": email.lower(), "name": name})
        return await self.database_service.update_admin(admin["id"], values)

    async def authenticate_admin(self, email: str, password: str) -> Optional[dict]:
        admin = await self.database_service.get_admin_by_email(email)
        if not admin or not self.verify_password(password, admin["password"]):
            return None
        return admin
