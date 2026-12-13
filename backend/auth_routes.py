
import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.auth_service import (
    create_user_session,
    get_session_user,
    revoke_user_session,
)
from backend.config import settings
from backend.database import get_db
from backend.models import User
from backend.security import hash_password, verify_password


router = APIRouter(prefix="/api/auth", tags=["Authentication"])

SESSION_COOKIE = "automis_session"

# -------------------------
# Password policy
# -------------------------

PASSWORD_MIN_LENGTH = 7
PASSWORD_MAX_LENGTH = 12


def validate_password_strength(password: str) -> str:
    """Validate the password against the registration security policy."""

    missing_requirements = []

    if not re.search(r"[A-Z]", password):
        missing_requirements.append("at least one uppercase letter (A-Z)")

    if not re.search(r"[a-z]", password):
        missing_requirements.append("at least one lowercase letter (a-z)")

    if not re.search(r"[0-9]", password):
        missing_requirements.append("at least one number (0-9)")

    # Spaces are not accepted as special characters.
    if not re.search(r"[^A-Za-z0-9\s]", password):
        missing_requirements.append("at least one special character")

    if missing_requirements:
        raise ValueError(
            "Password must contain " + ", ".join(missing_requirements) + "."
        )

    return password


# -------------------------
# Request and response models
# -------------------------

class RegisterRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=50)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(
        min_length=PASSWORD_MIN_LENGTH,
        max_length=PASSWORD_MAX_LENGTH,
    )

    @field_validator("first_name")
    @classmethod
    def validate_first_name(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("First name cannot be empty.")

        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Please enter a valid email address.")

        return value

    @field_validator("password")
    @classmethod
    def validate_registration_password(cls, value: str) -> str:
        return validate_password_strength(value)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class UserResponse(BaseModel):
    id: int
    first_name: str | None = None
    email: str
    is_active: bool


# -------------------------
# Security helpers
# -------------------------

def validate_request_origin(request: Request) -> None:
    """Reject browser requests from origins outside the configured allowlist."""
    origin = request.headers.get("origin")

    if not origin or origin not in settings.cors_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not allowed.",
        )


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=settings.access_token_expire_minutes * 60,
        httponly=True,
        secure=settings.app_env.lower() != "development",
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=settings.app_env.lower() != "development",
        samesite="lax",
    )


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    user = get_session_user(db, token)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    return user


# -------------------------
# Registration
# -------------------------

@router.post("/register", response_model=UserResponse, status_code=201)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    validate_request_origin(request)

    existing_user = db.scalar(
        select(User).where(User.email == payload.email)
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
                first_name=payload.first_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        is_active=True,
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    token = create_user_session(db, user.id)
    set_session_cookie(response, token)

    return user


# -------------------------
# Login
# -------------------------

@router.post("/login", response_model=UserResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    validate_request_origin(request)

    user = db.scalar(
        select(User).where(User.email == payload.email)
    )

    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_user_session(db, user.id)
    set_session_cookie(response, token)

    return user


# -------------------------
# Current user
# -------------------------

@router.get("/me", response_model=UserResponse)
def current_user(user: User = Depends(get_current_user)):
    return user


# -------------------------
# Logout
# -------------------------

@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    validate_request_origin(request)

    token = request.cookies.get(SESSION_COOKIE)

    if token:
        revoke_user_session(db, token)

    clear_session_cookie(response)

    return {"message": "Logged out successfully."}
