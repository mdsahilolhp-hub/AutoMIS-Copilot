
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from backend.auth_models import UserSession
from backend.config import settings
from backend.models import User


def utc_now_naive() -> datetime:
    """Return UTC time without timezone info for SQLite compatibility."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def generate_session_token() -> str:
    """Generate a cryptographically secure random session token."""
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """Hash a session token before storing it in the database."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_user_session(db: Session, user_id: int) -> str:
    """Create a database-backed session and return its raw token once."""
    token = generate_session_token()

    expires_at = utc_now_naive() + timedelta(
        minutes=settings.access_token_expire_minutes
    )

    session = UserSession(
        user_id=user_id,
        token_hash=hash_session_token(token),
        expires_at=expires_at,
    )

    db.add(session)
    db.commit()

    return token


def get_session_user(db: Session, token: str | None):
    """Return the active user associated with a valid session token."""
    if not token:
        return None

    token_hash = hash_session_token(token)

    session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == token_hash
        )
    )

    if session is None:
        return None

    if session.expires_at <= utc_now_naive():
        db.delete(session)
        db.commit()
        return None

    user = db.get(User, session.user_id)

    if user is None or not user.is_active:
        db.delete(session)
        db.commit()
        return None

    return user


def revoke_user_session(db: Session, token: str | None) -> bool:
    """Delete a session when the user logs out."""
    if not token:
        return False

    token_hash = hash_session_token(token)

    session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == token_hash
        )
    )

    if session is None:
        return False

    db.delete(session)
    db.commit()
    return True


def cleanup_expired_sessions(db: Session) -> int:
    """Remove expired sessions from the database."""
    result = db.execute(
        delete(UserSession).where(
            UserSession.expires_at <= utc_now_naive()
        )
    )

    db.commit()
    return result.rowcount or 0
