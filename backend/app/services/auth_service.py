"""Authentication and safe account provisioning services."""

from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import Professor, User
from app.schemas.auth import TokenResponse, UserProfile
from app.services.common import commit_session


def build_user_profile(user: User, db: Session) -> UserProfile:
    """Build public profile including professor details when applicable."""
    prof = None
    if user.role == "PROFESSOR":
        prof = db.query(Professor).filter(Professor.user_id == user.user_id).first()

    return UserProfile(
        user_id=user.user_id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=bool(user.is_active),
        last_login_at=user.last_login_at,
        professor_id=prof.professor_id if prof else None,
        employee_code=prof.employee_code if prof else None,
        department_name=prof.department_name if prof else None,
        designation=prof.designation if prof else None,
    )


def authenticate_user(db: Session, username_or_email: str, password: str) -> TokenResponse:
    """Verify credentials, enforce active status, and issue a JWT token."""
    identifier = username_or_email.strip()
    user = (
        db.query(User)
        .filter(or_(User.username == identifier, User.email == identifier))
        .first()
    )
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password.",
        )

    if not bool(user.is_active):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Contact the administrator.",
        )

    if user.role == "PROFESSOR":
        prof = db.query(Professor).filter(Professor.user_id == user.user_id).first()
        if prof is None or not bool(prof.is_active):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your professor profile is deactivated. Contact the administrator.",
            )

    user.last_login_at = datetime.now()
    commit_session(db, "Unable to update login timestamp.")

    settings = get_settings()
    profile = build_user_profile(user, db)
    extra = {"username": user.username}
    if profile.professor_id is not None:
        extra["professor_id"] = profile.professor_id

    token = create_access_token(
        subject=str(user.user_id),
        role=user.role,
        extra_claims=extra,
    )
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=profile,
    )


def create_admin_account(
    db: Session,
    username: str,
    email: str,
    full_name: str,
    password: str,
) -> User:
    """Create a new ADMIN account with a securely hashed password."""
    existing = (
        db.query(User)
        .filter(or_(User.username == username.strip(), User.email == email.strip().lower()))
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this username or email already exists.",
        )

    user = User(
        username=username.strip(),
        email=email.strip().lower(),
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        role="ADMIN",
        is_active=1,
    )
    db.add(user)
    commit_session(db, "Duplicate username or email.")
    db.refresh(user)
    return user


def reset_user_password(db: Session, username_or_email: str, new_password: str) -> User:
    """Safely update an existing user's password hash."""
    identifier = username_or_email.strip()
    user = (
        db.query(User)
        .filter(or_(User.username == identifier, User.email == identifier))
        .first()
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.password_hash = hash_password(new_password)
    commit_session(db, "Unable to update password.")
    db.refresh(user)
    return user
