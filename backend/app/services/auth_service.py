"""PitchBox Authentication & Role-Based Access Control (RBAC) Service.

Provides:
1. Argon2 password hashing via `pwdlib[argon2]` (no plain text storage).
2. Cryptographically signed JWT token creation and validation via `PyJWT` (explicit HS256).
3. Staff user store seeded with default demo credentials:
   - Owner: 9999999999 / owner123 (role="OWNER")
   - Manager: 8888888888 / manager123 (role="MANAGER")
   - Caretaker: 7777777777 / caretaker123 (role="CARETAKER")
4. FastAPI route dependency guards (`get_current_user`, `require_roles`).
"""
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from pwdlib import PasswordHash

from backend.app.core.config import settings

logger = logging.getLogger(__name__)

# Initialize Argon2 recommended password hasher
_pwd_hasher = PasswordHash.recommended()

# Bearer security scheme (auto_error=False so we can handle custom error messages)
_oauth2_scheme = HTTPBearer(auto_error=False)

DATA_DIR = Path("data")
STAFF_FILE = DATA_DIR / "staff_users.json"


# ==========================================
# Pydantic Schemas
# ==========================================

class UserAuthProfile(BaseModel):
    id: str
    name: str
    mobile: str
    role: str
    assigned_grounds: List[str] = Field(default_factory=list)
    permissions: Dict[str, bool] = Field(default_factory=dict)
    status: str = "Active"
    last_active: Optional[str] = None


class StaffUserRecord(BaseModel):
    id: str
    name: str
    mobile: str
    role: str
    assigned_grounds: List[str] = Field(default_factory=list)
    permissions: Dict[str, bool] = Field(default_factory=dict)
    status: str = "Active"
    last_active: str = "Just now"
    hashed_password: str


class StaffUserPublic(BaseModel):
    id: str
    name: str
    mobile: str
    role: str
    assigned_grounds: List[str] = Field(default_factory=list)
    permissions: Dict[str, bool] = Field(default_factory=dict)
    status: str = "Active"
    last_active: str = "Just now"


# ==========================================
# Cryptography & Token Helpers
# ==========================================

def hash_password(password: str) -> str:
    """Hashes a plaintext password using Argon2id."""
    return _pwd_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plaintext password against an Argon2 hash."""
    try:
        return _pwd_hasher.verify(plain_password, hashed_password)
    except Exception:
        return False


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Encodes a payload into a signed JWT access token with expiration."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"iat": now, "exp": expire})
    token = jwt.encode(
        to_encode,
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    return token


def decode_access_token(token: str) -> dict:
    """Decodes and validates a signed JWT token using the configured secret and algorithm."""
    return jwt.decode(
        token,
        settings.JWT_SECRET,
        algorithms=[settings.JWT_ALGORITHM],
    )


# ==========================================
# Staff Store & Seed Persistence
# ==========================================

def _clean_mobile(mobile: str) -> str:
    """Normalizes phone numbers by stripping country codes, spaces, dashes."""
    cleaned = "".join(c for c in mobile if c.isdigit())
    if cleaned.startswith("91") and len(cleaned) == 12:
        cleaned = cleaned[2:]
    return cleaned


_DEFAULT_STAFF: List[dict] = [
    {
        "id": "usr-owner-001",
        "name": "Arjun Nair (Owner)",
        "mobile": "9999999999",
        "role": "OWNER",
        "assigned_grounds": ["MCGA", "MCGB", "MCGC"],
        "status": "Active",
        "permissions": {
            "checkIn": True,
            "settleBalance": True,
            "approvePayments": True,
            "viewFinance": True,
        },
        "last_active": "Just now",
        "hashed_password": hash_password("owner123"),
    },
    {
        "id": "usr-manager-002",
        "name": "Salim Mohammed (Manager)",
        "mobile": "8888888888",
        "role": "MANAGER",
        "assigned_grounds": ["MCGA", "MCGB", "MCGC"],
        "status": "Active",
        "permissions": {
            "checkIn": True,
            "settleBalance": True,
            "approvePayments": True,
            "viewFinance": False,
        },
        "last_active": "15m ago",
        "hashed_password": hash_password("manager123"),
    },
    {
        "id": "usr-caretaker-003",
        "name": "Ramesh Kumar (Caretaker)",
        "mobile": "7777777777",
        "role": "CARETAKER",
        "assigned_grounds": ["MCGA", "MCGB"],
        "status": "Active",
        "permissions": {
            "checkIn": True,
            "settleBalance": True,
            "approvePayments": False,
            "viewFinance": False,
        },
        "last_active": "1h ago",
        "hashed_password": hash_password("caretaker123"),
    },
]


def load_staff_records() -> List[dict]:
    """Loads staff accounts from JSON storage, auto-seeding defaults if not present."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not STAFF_FILE.exists():
        save_staff_records(_DEFAULT_STAFF)
        return [dict(u) for u in _DEFAULT_STAFF]

    try:
        data = json.loads(STAFF_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list) and len(data) > 0:
            return data
    except Exception as e:
        logger.warning("Failed to parse staff_users.json: %s. Using default seed.", e)

    save_staff_records(_DEFAULT_STAFF)
    return [dict(u) for u in _DEFAULT_STAFF]


def save_staff_records(records: List[dict]) -> None:
    """Persists staff records to JSON storage."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STAFF_FILE.write_text(json.dumps(records, indent=2), encoding="utf-8")


def get_staff_by_mobile(mobile: str) -> Optional[dict]:
    """Finds a staff member by normalized mobile number."""
    cleaned = _clean_mobile(mobile)
    if not cleaned or len(cleaned) < 7:
        return None
    for staff in load_staff_records():
        staff_cleaned = _clean_mobile(staff.get("mobile", ""))
        if staff_cleaned and staff_cleaned == cleaned:
            return staff
    return None


def get_staff_by_id(user_id: str) -> Optional[dict]:
    """Finds a staff member by unique user ID."""
    for staff in load_staff_records():
        if staff.get("id") == user_id:
            return staff
    return None


def list_staff_public() -> List[StaffUserPublic]:
    """Returns all staff accounts without sensitive hashed passwords."""
    records = load_staff_records()
    results = []
    for r in records:
        results.append(
            StaffUserPublic(
                id=r["id"],
                name=r["name"],
                mobile=r["mobile"],
                role=r["role"],
                assigned_grounds=r.get("assigned_grounds", []),
                permissions=r.get("permissions", {}),
                status=r.get("status", "Active"),
                last_active=r.get("last_active", "Recently"),
            )
        )
    return results


def upsert_staff_user(user_data: dict) -> dict:
    """Inserts or updates a staff user account."""
    records = load_staff_records()
    user_id = user_data.get("id")
    cleaned_mobile = _clean_mobile(user_data.get("mobile", ""))

    existing_idx = None
    for idx, r in enumerate(records):
        if (user_id and r.get("id") == user_id) or (_clean_mobile(r.get("mobile", "")) == cleaned_mobile):
            existing_idx = idx
            break

    if existing_idx is not None:
        rec = records[existing_idx]
        for k, v in user_data.items():
            if k == "password" and v:
                rec["hashed_password"] = hash_password(v)
            elif k != "password":
                rec[k] = v
        records[existing_idx] = rec
        save_staff_records(records)
        return rec
    else:
        new_id = user_id or f"usr-{int(datetime.now().timestamp())}"
        new_rec = {
            "id": new_id,
            "name": user_data.get("name", "Staff Member"),
            "mobile": user_data.get("mobile", ""),
            "role": user_data.get("role", "CARETAKER").upper(),
            "assigned_grounds": user_data.get("assigned_grounds", ["MCGA"]),
            "status": user_data.get("status", "Active"),
            "permissions": user_data.get("permissions", {}),
            "last_active": "Just now",
            "hashed_password": hash_password(user_data.get("password", "temp123")),
        }
        records.append(new_rec)
        save_staff_records(records)
        return new_rec


def delete_staff_user(user_id: str) -> bool:
    """Deletes or archives a staff user account."""
    records = load_staff_records()
    filtered = [r for r in records if r.get("id") != user_id]
    if len(filtered) < len(records):
        save_staff_records(filtered)
        return True
    return False


# ==========================================
# FastAPI Dependency Guards & RBAC
# ==========================================

async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_oauth2_scheme),
) -> UserAuthProfile:
    """Validates the Authorization Bearer JWT and returns the verified user profile."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    raw_token = credentials.credentials
    try:
        payload = decode_access_token(raw_token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except (jwt.PyJWTError, Exception) as exc:
        logger.debug("JWT decode failure: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    mobile = payload.get("mobile")

    staff = (get_staff_by_id(user_id) if user_id else None) or (get_staff_by_mobile(mobile) if mobile else None)
    if not staff:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if staff.get("status") == "Suspended":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended. Contact facility administrator.",
        )

    return UserAuthProfile(
        id=staff["id"],
        name=staff["name"],
        mobile=staff["mobile"],
        role=staff["role"].upper(),
        assigned_grounds=staff.get("assigned_grounds", []),
        permissions=staff.get("permissions", {}),
        status=staff.get("status", "Active"),
        last_active=staff.get("last_active"),
    )


def require_roles(*allowed_roles: str):
    """Enforces that the authenticated user possesses one of the specified roles."""
    def role_checker(current_user: UserAuthProfile = Depends(get_current_user)) -> UserAuthProfile:
        user_role = current_user.role.upper().replace(" ", "_")
        normalized_allowed = [r.upper().replace(" ", "_") for r in allowed_roles]

        # OWNER and SUPER_ADMIN are considered equivalent top-tier roles
        if "OWNER" in normalized_allowed and user_role in ("OWNER", "SUPER_ADMIN", "ADMIN"):
            return current_user

        if user_role in normalized_allowed:
            return current_user

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: Role '{current_user.role}' lacks permission for this resource",
        )

    return role_checker
