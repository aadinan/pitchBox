"""PitchBox Authentication API Endpoints (/api/v1/auth).

Provides:
- POST /api/v1/auth/login: Authenticates staff via mobile & Argon2 password, issuing JWT access token.
- GET  /api/v1/auth/me: Returns verified user profile and role permissions.
"""
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from backend.app.core.config import settings
from backend.app.services.auth_service import (
    UserAuthProfile,
    get_current_user,
    get_staff_by_mobile,
    verify_password,
    hash_password,
    create_access_token,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication & RBAC"])

# Constant dummy hash to eliminate timing side-channel on non-existent account lookups
_DUMMY_ARGON2_HASH = hash_password("dummy_password_timing_mitigation_1234567890")


# ==========================================
# Request / Response Schemas
# ==========================================

class LoginRequest(BaseModel):
    mobile: str = Field(..., min_length=7, max_length=20, description="Staff mobile number")
    password: str = Field(..., min_length=1, max_length=100, description="Plaintext password")


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserAuthProfile


# ==========================================
# Endpoints
# ==========================================

@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest):
    """Authenticates staff member and issues a signed JWT access token."""
    staff = get_staff_by_mobile(payload.mobile)
    target_hash = staff.get("hashed_password", _DUMMY_ARGON2_HASH) if staff else _DUMMY_ARGON2_HASH

    # Offload CPU-intensive Argon2 verification to worker threadpool so event loop remains unblocked
    is_password_valid = await run_in_threadpool(verify_password, payload.password, target_hash)

    if not staff or not is_password_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid mobile number or password",
        )

    if staff.get("status") == "Suspended":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your staff account has been suspended. Please contact the owner.",
        )

    # Issue JWT token
    token_data = {
        "sub": staff["id"],
        "mobile": staff["mobile"],
        "role": staff["role"].upper(),
        "name": staff["name"],
    }
    access_token = create_access_token(token_data)

    user_profile = UserAuthProfile(
        id=staff["id"],
        name=staff["name"],
        mobile=staff["mobile"],
        role=staff["role"].upper(),
        assigned_grounds=staff.get("assigned_grounds", []),
        permissions=staff.get("permissions", {}),
        status=staff.get("status", "Active"),
        last_active=staff.get("last_active"),
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user_profile,
    )


@router.get("/me", response_model=UserAuthProfile)
async def get_my_profile(
    current_user: UserAuthProfile = Depends(get_current_user),
):
    """Returns the authenticated staff member's profile and RBAC permissions."""
    return current_user
