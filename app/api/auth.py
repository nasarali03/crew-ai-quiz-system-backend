from datetime import datetime, timedelta, timezone
import os
from typing import Optional

from dotenv import load_dotenv
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
import httpx
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.schemas import (
    AdminCreate,
    AdminResponse,
    EmailVerification,
    ResendVerification,
    Token,
    TokenData,
)
from app.services import account_emails
from app.services.auth_service import AuthService, is_super_admin, sign_in_problem, to_response
from app.services.database_service import DatabaseService

load_dotenv()

router = APIRouter()

# Security
SECRET_KEY = os.getenv("JWT_SECRET")
if not SECRET_KEY:
    raise RuntimeError("JWT_SECRET must be set")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")


def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


async def get_current_admin(token: str = Depends(oauth2_scheme), db=Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        admin_id: Optional[str] = payload.get("sub")
        if admin_id is None:
            raise credentials_exception
        TokenData(admin_id=admin_id)
    except JWTError:
        raise credentials_exception

    admin = await DatabaseService(db).get_admin_by_id(admin_id)
    if admin is None or sign_in_problem(admin):
        raise credentials_exception
    return admin


async def require_super_admin(admin=Depends(get_current_admin)):
    if not is_super_admin(admin["email"]):
        raise HTTPException(status_code=403, detail="Super admin only")
    return admin


def _verification_token(admin_id: str) -> str:
    # No "sub" claim, so this can never be used as a login token.
    expire = datetime.now(timezone.utc) + timedelta(hours=24)
    return jwt.encode({"verify": admin_id, "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)


def _login_token(admin: dict) -> dict:
    problem = sign_in_problem(admin)
    if problem:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=problem)
    return {"access_token": create_access_token({"sub": admin["id"]}), "token_type": "bearer"}


@router.post("/register", response_model=AdminResponse)
async def register_admin(
    admin_data: AdminCreate, background: BackgroundTasks, db=Depends(get_db)
):
    """Sign up as a professor. The account needs email verification and approval."""
    try:
        admin = await AuthService(db).register(admin_data)
    except (ValueError, IntegrityError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admin with this email already exists",
        )
    background.add_task(
        account_emails.send_verification, admin["email"], _verification_token(admin["id"])
    )
    return to_response(admin)


@router.post("/verify-email", response_model=AdminResponse)
async def verify_email(data: EmailVerification, db=Depends(get_db)):
    """The password is required so a link cannot activate someone else's sign-up."""
    invalid = HTTPException(status_code=400, detail="Invalid or expired link, or wrong password")
    try:
        admin_id = jwt.decode(data.token, SECRET_KEY, algorithms=[ALGORITHM]).get("verify")
    except JWTError:
        raise invalid
    service = DatabaseService(db)
    admin = await service.get_admin_by_id(admin_id) if admin_id else None
    if not admin or not AuthService(db).verify_password(data.password, admin["password"]):
        raise invalid
    if not admin["email_verified_at"]:
        admin = await service.update_admin(
            admin["id"], {"email_verified_at": datetime.now(timezone.utc)}
        )
    return to_response(admin)


@router.post("/resend-verification")
async def resend_verification(
    data: ResendVerification, background: BackgroundTasks, db=Depends(get_db)
):
    admin = await DatabaseService(db).get_admin_by_email(data.email)
    if admin and not admin["email_verified_at"]:
        background.add_task(
            account_emails.send_verification, admin["email"], _verification_token(admin["id"])
        )
    # Same answer either way, so this cannot be used to look up accounts.
    return {"message": "If that account needs verification, a new link is on its way"}


@router.post("/login", response_model=Token)
async def login_admin(
    form_data: OAuth2PasswordRequestForm = Depends(), db=Depends(get_db)
):
    """Login admin and return access token."""
    admin = await AuthService(db).authenticate_admin(form_data.username, form_data.password)
    if not admin:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _login_token(admin)


@router.get("/me", response_model=AdminResponse)
async def read_admin_me(current_admin=Depends(get_current_admin)):
    """Get current admin information."""
    return to_response(current_admin)


@router.post("/google", response_model=Token)
async def google_login(request: dict, db=Depends(get_db)):
    """Login with Google OAuth token."""
    google_token = request.get("google_token")
    if not google_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google token is required",
        )

    client_id = os.getenv("GOOGLE_CLIENT_ID")
    if not client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google login is not configured",
        )

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            token_info = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"access_token": google_token},
            )
            # Reject tokens Google issued to some other application.
            if token_info.status_code != 200 or token_info.json().get("aud") != client_id:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid Google token",
                )
            google_response = await client.get(
                "https://www.googleapis.com/oauth2/v1/userinfo",
                params={"access_token": google_token},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not verify Google token: {exc}",
        )

    if google_response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google token",
        )

    google_user = google_response.json()
    email = google_user.get("email")
    name = google_user.get("name", email.split("@")[0] if email else "Admin")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email not provided by Google",
        )

    if not google_user.get("verified_email"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Google has not verified this email",
        )

    return _login_token(await AuthService(db).google_account(email, name))
