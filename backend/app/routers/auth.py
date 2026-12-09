"""Authentication API routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse, UserProfile
from app.schemas.common import MessageResponse
from app.services.auth_service import authenticate_user, build_user_profile

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse, summary="Authenticate user and issue JWT")
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate an Admin or Professor by username or email and return a signed JWT token."""
    return authenticate_user(db, payload.username_or_email, payload.password)


@router.get("/me", response_model=UserProfile, summary="Get current authenticated user profile")
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfile:
    """Return profile details for the currently logged-in user."""
    return build_user_profile(current_user, db)


@router.post("/logout", response_model=MessageResponse, summary="Log out current session")
def logout(_current_user: User = Depends(get_current_user)) -> MessageResponse:
    """Acknowledge client logout for stateless JWT authentication."""
    return MessageResponse(message="Logged out successfully.")
