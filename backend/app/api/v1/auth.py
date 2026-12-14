"""PitchBox Authentication API Endpoints (/api/v1/auth).

Provides:
- POST /api/v1/auth/login: Authenticates staff via mobile & Argon2 password, issuing JWT access token.
- GET  /api/v1/auth/me: Returns verified user profile and role permissions.
"""
import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from backend.app.core.config import settings
from backend.app.services.auth_service import (
    UserAuthProfile,
    create_access_token,
    get_current_user,
    get_staff_by_mobile,
    hash_password,
    verify_password,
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
    trusted_device: bool = Field(
        default=False,
        description="When true, issues a 90-day JWT session for trusted caretaker devices.",
    )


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

    role_upper = staff["role"].upper()
    turf_id = staff.get("turf_id")
    if turf_id is None and role_upper != "SUPER_ADMIN":
        from backend.app.core.config import DEFAULT_TURF_ID
        turf_id = str(DEFAULT_TURF_ID)

    customer_id = staff.get("customer_id") or "cust_demo_001"
    is_demo = bool(staff.get("is_demo", False))
    must_reset_password = bool(staff.get("must_reset_password", False))

    # Issue JWT token with multi-tenant claims
    token_data = {
        "sub": staff["id"],
        "customer_id": customer_id,
        "turf_id": turf_id,
        "role": role_upper,
        "is_demo": is_demo,
        "assigned_grounds": staff.get("assigned_grounds", []),
        "mobile": staff["mobile"],
        "name": staff["name"],
    }
    expires_delta = (
        timedelta(days=90)
        if payload.trusted_device
        else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    access_token = create_access_token(token_data, expires_delta=expires_delta)

    user_profile = UserAuthProfile(
        id=staff["id"],
        name=staff["name"],
        mobile=staff["mobile"],
        role=role_upper,
        assigned_grounds=staff.get("assigned_grounds", []),
        permissions=staff.get("permissions", {}),
        status=staff.get("status", "Active"),
        last_active=staff.get("last_active"),
        customer_id=customer_id,
        turf_id=turf_id,
        is_demo=is_demo,
        must_reset_password=must_reset_password,
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=int(expires_delta.total_seconds()),
        user=user_profile,
    )


@router.get("/me", response_model=UserAuthProfile)
async def get_my_profile(
    current_user: UserAuthProfile = Depends(get_current_user),
):
    """Returns the authenticated staff member's profile and RBAC permissions."""
    return current_user
