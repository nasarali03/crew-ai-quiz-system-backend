from typing import Optional

from passlib.context import CryptContext

from app.models.schemas import AdminCreate, AdminResponse
from app.services.database_service import DatabaseService

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthService:
    def __init__(self, db):
        self.db = db
        self.database_service = DatabaseService(db)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        try:
            return pwd_context.verify(plain_password, hashed_password)
        except Exception:
            # The seeded default API admin has a deliberately invalid password hash.
            return False

    def get_password_hash(self, password: str) -> str:
        return pwd_context.hash(password)

    async def create_admin(self, admin_data: AdminCreate) -> AdminResponse:
        """Create a new admin user."""
        existing_admin = await self.database_service.get_admin_by_email(admin_data.email)
        if existing_admin:
            raise ValueError("Admin with this email already exists")

        hashed_password = self.get_password_hash(admin_data.password)
        admin = await self.database_service.create_admin(
            {
                "email": admin_data.email,
                "password": hashed_password,
                "name": admin_data.name,
            }
        )

        return AdminResponse(
            id=admin["id"],
            email=admin["email"],
            name=admin["name"],
            created_at=admin["created_at"],
        )

    async def get_admin_by_email(self, email: str) -> Optional[AdminResponse]:
        admin = await self.database_service.get_admin_by_email(email)
        if not admin:
            return None
        return AdminResponse(
            id=admin["id"],
            email=admin["email"],
            name=admin["name"],
            created_at=admin["created_at"],
        )

    async def authenticate_admin(self, email: str, password: str) -> Optional[AdminResponse]:
        """Authenticate admin with email and password."""
        admin = await self.database_service.get_admin_by_email(email)
        if not admin:
            return None

        if not self.verify_password(password, admin["password"]):
            return None

        return AdminResponse(
            id=admin["id"],
            email=admin["email"],
            name=admin["name"],
            created_at=admin["created_at"],
        )
