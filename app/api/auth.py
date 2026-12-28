from datetime import datetime, timedelta, timezone
import os
import secrets
from typing import Optional

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
import httpx
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.schemas import AdminCreate, AdminResponse, Token, TokenData
from app.services.auth_service import AuthService, is_allowed_admin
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
    if admin is None or not is_allowed_admin(admin["email"]):
        raise credentials_exception
    return admin


@router.post("/register", response_model=AdminResponse)
async def register_admin(admin_data: AdminCreate, db=Depends(get_db)):
    """Register a new admin."""
    if not is_allowed_admin(admin_data.email):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This email is not allowed to register as an admin",
        )
    auth_service = AuthService(db)
    try:
        return await auth_service.create_admin(admin_data)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except IntegrityError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admin with this email already exists",
        )


@router.post("/login", response_model=Token)
async def login_admin(
    form_data: OAuth2PasswordRequestForm = Depends(), db=Depends(get_db)
):
    """Login admin and return access token."""
    auth_service = AuthService(db)
    admin = await auth_service.authenticate_admin(form_data.username, form_data.password)
    if not admin:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": admin.id}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=AdminResponse)
async def read_admin_me(current_admin=Depends(get_current_admin)):
    """Get current admin information."""
    return current_admin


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

    if not google_user.get("verified_email") or not is_allowed_admin(email):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This Google account is not allowed to sign in as an admin",
        )

    auth_service = AuthService(db)
    admin = await auth_service.get_admin_by_email(email)
    if not admin:
        admin = await auth_service.create_admin(
            AdminCreate(
                name=name,
                email=email,
                # Unguessable: this account signs in through Google.
                password=secrets.token_urlsafe(32),
            )
        )

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": admin.id}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}
