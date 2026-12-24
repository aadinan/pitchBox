"""PitchBox Authentication & Role-Based Access Control (RBAC) Service.

Provides:
1. Argon2 password hashing via `pwdlib[argon2]` (no plain text storage).
2. Cryptographically signed JWT token creation and validation via `PyJWT` (explicit HS256).
3. Staff user store seeded with default demo credentials:
   - Super Admin: 9000000000 / superadmin123 (role="SUPER_ADMIN")
   - Owner: 9999999999 / owner123 (role="OWNER", is_demo=True)
   - Manager: 8888888888 / manager123 (role="MANAGER", is_demo=True)
   - Caretaker: 7777777777 / caretaker123 (role="CARETAKER", is_demo=True)
4. FastAPI route dependency guards (`get_current_user`, `require_roles`, `resolve_tenant_scope`).
"""
import json
import logging
import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError

from backend.app.core.config import (
    CURRENT_TERMS_VERSION,
    DEFAULT_TURF_ID,
    DEFAULT_TURF_ID_STR,
    settings,
)
from backend.app.models.staff import (
    StaffUserPublic,
    StaffUserRecord,
    StaffUserUpsertRequest,
    UserAuthProfile,
    UserRole,
)
from backend.app.services.ground_registry import ground_registry

DEFAULT_DEMO_TURF_ID_STR: str = DEFAULT_TURF_ID_STR

__all__ = [
    "CURRENT_TERMS_VERSION",
    "DEFAULT_DEMO_TURF_ID_STR",
    "DEFAULT_TURF_ID",
    "DEFAULT_TURF_ID_STR",
    "StaffUserPublic",
    "StaffUserRecord",
    "StaffUserUpsertRequest",
    "UserAuthProfile",
    "UserRole",
    "assert_ground_access",
    "assert_turf_access",
    "create_access_token",
    "decode_access_token",
    "delete_staff_user",
    "get_current_user",
    "get_optional_current_user",
    "get_staff_by_id",
    "get_staff_by_mobile",
    "get_staff_user_by_id",
    "hash_password",
    "list_staff_public",
    "load_staff_records",
    "record_staff_terms_acceptance",
    "require_roles",
    "resolve_tenant_scope",
    "save_staff_records",
    "update_staff_status_by_customer_id",
    "upsert_staff_user",
    "verify_password",
]

logger = logging.getLogger(__name__)

# Initialize Argon2 recommended password hasher
_pwd_hasher = PasswordHash.recommended()

# Bearer security scheme (auto_error=False so we can handle custom error messages)
_oauth2_scheme = HTTPBearer(auto_error=False)

DATA_DIR = Path("data")
STAFF_FILE = DATA_DIR / "staff_users.json"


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
    except (ValueError, TypeError, RuntimeError, KeyError, PwdlibError):
        return False
    except Exception:  # noqa: BLE001
        return False


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Encodes a payload into a signed JWT access token with expiration and multi-tenant claims."""
    to_encode = data.copy()
    now = datetime.now(UTC)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"iat": now, "exp": expire})

    # Ensure standard multi-tenant claims default cleanly if omitted
    if "customer_id" not in to_encode:
        to_encode["customer_id"] = "cust_demo_001"
    if "turf_id" not in to_encode:
        role = str(to_encode.get("role", "")).upper()
        to_encode["turf_id"] = None if role == "SUPER_ADMIN" else str(DEFAULT_TURF_ID)
    if "is_demo" not in to_encode:
        to_encode["is_demo"] = False
    if "assigned_grounds" not in to_encode:
        to_encode["assigned_grounds"] = []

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


_DEFAULT_STAFF: list[dict] = [
    {
        "id": "usr-owner-001",
        "name": "Arjun Nair (Owner)",
        "mobile": "9999999999",
        "role": "OWNER",
        "assigned_grounds": ["MCGA", "MCGB", "MCGC"],
        "status": "Active",
        "customer_id": "cust_demo_001",
        "turf_id": str(DEFAULT_TURF_ID),
        "is_demo": True,
        "must_reset_password": False,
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
        "customer_id": "cust_demo_001",
        "turf_id": str(DEFAULT_TURF_ID),
        "is_demo": True,
        "must_reset_password": False,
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
        "customer_id": "cust_demo_001",
        "turf_id": str(DEFAULT_TURF_ID),
        "is_demo": True,
        "must_reset_password": False,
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

_SUPER_ADMIN_HASH_CACHE: dict[str, str] = {}


def _get_super_admin_seed() -> dict | None:
    """Resolves the Super Admin seed record from settings/env or dev/test fallback."""
    env_mode = (settings.ENVIRONMENT or "").strip().lower()
    raw_mobile = getattr(settings, "SUPER_ADMIN_MOBILE", None) or os.getenv("SUPER_ADMIN_MOBILE")
    raw_password = getattr(settings, "SUPER_ADMIN_PASSWORD", None) or os.getenv("SUPER_ADMIN_PASSWORD")

    if not raw_mobile or not raw_password:
        if env_mode in ("test", "development", "dev", "local"):
            raw_mobile = raw_mobile or "9000000000"
            raw_password = raw_password or "superadmin123"
        else:
            return None

    cleaned_mobile = _clean_mobile(str(raw_mobile))
    pwd_str = str(raw_password)
    if pwd_str not in _SUPER_ADMIN_HASH_CACHE:
        _SUPER_ADMIN_HASH_CACHE[pwd_str] = hash_password(pwd_str)

    return {
        "id": "usr-superadmin-001",
        "name": "Super Admin (BoxMyPitch HQ)",
        "mobile": cleaned_mobile,
        "role": "SUPER_ADMIN",
        "customer_id": "cust_pitchbox_hq",
        "turf_id": None,
        "is_demo": False,
        "must_reset_password": False,
        "assigned_grounds": ["*"],
        "permissions": {
            "superAdmin": True,
            "viewFinance": True,
            "manageTenants": True,
            "checkIn": True,
            "settleBalance": True,
            "approvePayments": True,
        },
        "status": "Active",
        "last_active": "Just now",
        "hashed_password": _SUPER_ADMIN_HASH_CACHE[pwd_str],
    }


def _merge_super_admin(records: list[dict]) -> list[dict]:
    """Ensures the Super Admin account is present and synced in the staff list if configured."""
    sa_seed = _get_super_admin_seed()
    if not sa_seed:
        return [dict(r) for r in records]

    sa_mobile = _clean_mobile(sa_seed["mobile"])
    found = False
    merged = []
    for r in records:
        rec = dict(r)
        if rec.get("id") == sa_seed["id"] or _clean_mobile(rec.get("mobile", "")) == sa_mobile:
            found = True
            rec["hashed_password"] = sa_seed["hashed_password"]
            rec["role"] = "SUPER_ADMIN"
            rec["customer_id"] = sa_seed.get("customer_id", "cust_pitchbox_hq")
            rec["turf_id"] = sa_seed.get("turf_id")
            rec["permissions"] = sa_seed.get("permissions", rec.get("permissions", {}))
        merged.append(rec)

    if not found:
        merged.insert(0, dict(sa_seed))
    return merged


_STAFF_CACHE: list[dict] | None = None
_STAFF_CACHE_MTIME: float = 0.0


def load_staff_records() -> list[dict]:
    """Loads staff accounts from JSON storage with in-memory mtime-invalidated caching,
    auto-seeding defaults in development/test.
    """
    global _STAFF_CACHE, _STAFF_CACHE_MTIME

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    env_mode = (settings.ENVIRONMENT or "").strip().lower()
    allow_seed = env_mode in ("test", "development", "dev", "local")

    if not STAFF_FILE.exists():
        _STAFF_CACHE = None
        _STAFF_CACHE_MTIME = 0.0
        if allow_seed:
            seeded = _merge_super_admin(_DEFAULT_STAFF)
            save_staff_records(seeded)
            return [dict(u) for u in seeded]
        logger.warning(
            "staff_users.json missing in '%s' environment; skipping default credential seeding.",
            settings.ENVIRONMENT,
        )
        sa = _get_super_admin_seed()
        return [dict(sa)] if sa else []

    try:
        current_mtime = STAFF_FILE.stat().st_mtime
        if _STAFF_CACHE is not None and current_mtime == _STAFF_CACHE_MTIME:
            merged_cache = _merge_super_admin(_STAFF_CACHE)
            if merged_cache != _STAFF_CACHE:
                save_staff_records(merged_cache)
            return [dict(u) for u in merged_cache]

        data = json.loads(STAFF_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list) and len(data) > 0:
            modified = False
            for r in data:
                if r.get("id") in ("usr-owner-001", "usr-manager-002", "usr-caretaker-003"):
                    if "customer_id" not in r:
                        r["customer_id"] = "cust_demo_001"
                        modified = True
                    if not r.get("turf_id"):
                        r["turf_id"] = str(DEFAULT_TURF_ID)
                        modified = True
                    if "is_demo" not in r:
                        r["is_demo"] = True
                        modified = True
                    if "must_reset_password" not in r:
                        r["must_reset_password"] = False
                        modified = True
            merged = _merge_super_admin(data)
            if modified or merged != data:
                save_staff_records(merged)
                return [dict(u) for u in merged]
            _STAFF_CACHE = [dict(u) for u in merged]
            _STAFF_CACHE_MTIME = current_mtime
            return [dict(u) for u in _STAFF_CACHE]
    except (OSError, json.JSONDecodeError, ValueError) as e:
        logger.warning("Failed to parse staff_users.json: %s.", e)

    if allow_seed:
        seeded = _merge_super_admin(_DEFAULT_STAFF)
        save_staff_records(seeded)
        return [dict(u) for u in seeded]
    sa = _get_super_admin_seed()
    return [dict(sa)] if sa else []


def save_staff_records(records: list[dict]) -> None:
    """Persists staff records to JSON storage and updates the in-memory cache."""
    global _STAFF_CACHE, _STAFF_CACHE_MTIME

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STAFF_FILE.write_text(json.dumps(records, indent=2), encoding="utf-8")
    _STAFF_CACHE = [dict(u) for u in records]
    try:
        _STAFF_CACHE_MTIME = STAFF_FILE.stat().st_mtime
    except OSError:
        _STAFF_CACHE_MTIME = 0.0


def get_staff_by_mobile(mobile: str) -> dict | None:
    """Finds a staff member by normalized mobile number."""
    cleaned = _clean_mobile(mobile)
    if not cleaned or len(cleaned) < 7:
        return None
    for staff in load_staff_records():
        staff_cleaned = _clean_mobile(staff.get("mobile", ""))
        if staff_cleaned and staff_cleaned == cleaned:
            return staff
    return None


def get_staff_by_id(user_id: str) -> dict | None:
    """Finds a staff member by unique user ID."""
    for staff in load_staff_records():
        if staff.get("id") == user_id:
            return staff
    return None


get_staff_user_by_id = get_staff_by_id


def list_staff_public() -> list[StaffUserPublic]:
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
                customer_id=r.get("customer_id", "cust_demo_001"),
                turf_id=r.get("turf_id"),
                is_demo=bool(r.get("is_demo", False)),
                must_reset_password=bool(r.get("must_reset_password", False)),
            )
        )
    return results


_VALID_STAFF_ROLES = {"SUPER_ADMIN", "OWNER", "MANAGER", "CARETAKER"}


def upsert_staff_user(user_data: dict) -> dict:
    """Inserts or updates a staff user account safely (no hashed_password overwrite, no temp123 fallback)."""
    if "hashed_password" in user_data:
        raise ValueError("Direct 'hashed_password' modification is not permitted.")

    records = load_staff_records()
    user_id = user_data.get("id")
    cleaned_mobile = _clean_mobile(user_data.get("mobile", ""))

    role_val = user_data.get("role")
    if role_val is not None:
        normalized_role = str(role_val).strip().upper()
        if normalized_role not in _VALID_STAFF_ROLES:
            raise ValueError(
                f"Invalid staff role '{role_val}'. Must be one of: SUPER_ADMIN, OWNER, MANAGER, CARETAKER."
            )
    else:
        normalized_role = "CARETAKER"

    existing_idx = None
    for idx, r in enumerate(records):
        if (user_id and r.get("id") == user_id) or (
            cleaned_mobile and _clean_mobile(r.get("mobile", "")) == cleaned_mobile
        ):
            existing_idx = idx
            break

    allowed_update_fields = {
        "name",
        "mobile",
        "assigned_grounds",
        "permissions",
        "status",
        "customer_id",
        "turf_id",
        "is_demo",
        "must_reset_password",
    }

    if existing_idx is not None:
        rec = records[existing_idx]
        for k, v in user_data.items():
            if k == "password" and v:
                rec["hashed_password"] = hash_password(v)
            elif k == "role" and v is not None:
                rec["role"] = normalized_role
            elif k in allowed_update_fields and v is not None:
                rec[k] = v
        records[existing_idx] = rec
        save_staff_records(records)
        return rec
    else:
        raw_password = user_data.get("password")
        if not raw_password or not str(raw_password).strip():
            raise ValueError("Password is required when creating a new staff account.")

        new_id = user_id or f"usr-{int(datetime.now().timestamp())}"
        default_turf = None if normalized_role == "SUPER_ADMIN" else str(DEFAULT_TURF_ID)
        new_rec = {
            "id": new_id,
            "name": user_data.get("name", "Staff Member"),
            "mobile": user_data.get("mobile", ""),
            "role": normalized_role,
            "assigned_grounds": user_data.get("assigned_grounds", ["MCGA"]),
            "status": user_data.get("status", "Active"),
            "permissions": user_data.get("permissions", {}),
            "customer_id": user_data.get("customer_id") or "cust_demo_001",
            "turf_id": user_data.get("turf_id") or default_turf,
            "is_demo": bool(user_data.get("is_demo", False)),
            "must_reset_password": bool(user_data.get("must_reset_password", False)),
            "last_active": "Just now",
            "hashed_password": hash_password(str(raw_password)),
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


def update_staff_status_by_customer_id(customer_id: str, new_status: str) -> int:
    """Updates the account status for all non-SUPER_ADMIN staff matching customer_id."""
    records = load_staff_records()
    updated_count = 0
    for rec in records:
        if str(rec.get("role", "")).upper() == "SUPER_ADMIN":
            continue
        if rec.get("customer_id") == customer_id and rec.get("status") != new_status:
            rec["status"] = new_status
            updated_count += 1
    if updated_count > 0:
        save_staff_records(records)
    return updated_count


def record_staff_terms_acceptance(
    user_id: str,
    terms_accepted_at: datetime,
    terms_version: str,
    terms_accepted_ip: str | None = None,
    terms_accepted_ua: str | None = None,
) -> bool:
    """Persists electronic terms acceptance telemetry on the staff JSON record."""
    records = load_staff_records()
    updated = False
    iso_ts = terms_accepted_at.isoformat()
    for rec in records:
        if rec.get("id") == user_id:
            rec["terms_accepted_at"] = iso_ts
            rec["terms_version"] = terms_version
            rec["terms_accepted_ip"] = terms_accepted_ip
            rec["terms_accepted_ua"] = terms_accepted_ua
            rec["last_active"] = "Just now"
            updated = True
            break
    if updated:
        try:
            save_staff_records(records)
        except OSError as exc:
            logger.warning("Failed to persist terms telemetry to staff store: %s", exc)
    return updated


# ==========================================
# FastAPI Dependency Guards & RBAC
# ==========================================

async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_oauth2_scheme),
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
    except (jwt.PyJWTError, ValueError) as exc:
        logger.debug("JWT decode failure: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user_id = payload.get("sub")
    mobile = payload.get("mobile")

    staff = (get_staff_by_id(user_id) if user_id else None) or (
        get_staff_by_mobile(mobile) if mobile else None
    )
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

    role_upper = staff["role"].upper()
    customer_id = staff.get("customer_id") or payload.get("customer_id") or "cust_demo_001"

    turf_id = staff.get("turf_id") or payload.get("turf_id")
    if turf_id is None and role_upper != "SUPER_ADMIN":
        turf_id = str(DEFAULT_TURF_ID)

    is_demo = bool(staff.get("is_demo", payload.get("is_demo", False)))
    must_reset_password = bool(
        staff.get("must_reset_password", payload.get("must_reset_password", False))
    )

    return UserAuthProfile(
        id=staff["id"],
        name=staff["name"],
        mobile=staff["mobile"],
        role=role_upper,
        assigned_grounds=staff.get("assigned_grounds", payload.get("assigned_grounds", [])),
        permissions=staff.get("permissions", {}),
        status=staff.get("status", "Active"),
        last_active=staff.get("last_active"),
        customer_id=customer_id,
        turf_id=turf_id,
        is_demo=is_demo,
        must_reset_password=must_reset_password,
        terms_accepted_at=staff.get("terms_accepted_at"),
        terms_version=staff.get("terms_version"),
    )


async def get_optional_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_oauth2_scheme),
) -> UserAuthProfile | None:
    """Returns the verified staff user if a valid Bearer JWT is supplied, otherwise None."""
    if not credentials or not credentials.credentials:
        return None
    try:
        return await get_current_user(credentials)
    except HTTPException:
        return None


def resolve_tenant_scope(
    current_user: UserAuthProfile = Depends(get_current_user),
    requested_turf_id: str | uuid.UUID | None = None,
) -> str:
    """Enforces strict multi-tenant isolation.
    - SUPER_ADMIN: Can access any specified turf_id; defaults to demo turf if omitted.
    - OWNER, MANAGER, CARETAKER: Must match current_user.turf_id; raises 403 Forbidden ('Cross-tenant access denied') if mismatched.
    """
    user_role = (current_user.role or "").upper().replace(" ", "_")

    if user_role == "SUPER_ADMIN":
        if requested_turf_id is not None and str(requested_turf_id).strip():
            return str(requested_turf_id).strip()
        return str(DEFAULT_TURF_ID)

    user_turf_id = current_user.turf_id or str(DEFAULT_TURF_ID)
    user_turf_str = str(user_turf_id).strip().lower()

    if requested_turf_id is not None and str(requested_turf_id).strip():
        req_turf_str = str(requested_turf_id).strip().lower()
        if req_turf_str != user_turf_str:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-tenant access denied",
            )
        return str(requested_turf_id).strip()

    return str(user_turf_id).strip()


def assert_turf_access(current_user: UserAuthProfile, turf_id: Any | None) -> None:
    """Enforces turf_id scope for tenant-bound accounts.

    SUPER_ADMIN has cross-tenant access.
    CARETAKER accounts are restricted to their authorized turf_id if configured.
    """
    user_role = current_user.role.upper().replace(" ", "_")
    if user_role == "SUPER_ADMIN":
        return
    if user_role != "CARETAKER":
        return
    if turf_id is None:
        return
    user_turf = getattr(current_user, "turf_id", None)
    if not user_turf:
        return
    if str(turf_id).strip().lower() != str(user_turf).strip().lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: Caretaker account does not have access to turf '{turf_id}'.",
        )


def assert_ground_access(current_user: UserAuthProfile, ground_code: str) -> None:
    """Enforces assigned_grounds scope for CARETAKER accounts.

    SUPER_ADMIN, OWNER, and MANAGER roles have full facility access.
    CARETAKER accounts must be explicitly assigned to every physical ground unit
    covered by `ground_code` (for example, FULL_7S requires both MCGA and MCGB).
    """
    user_role = current_user.role.upper().replace(" ", "_")
    if user_role == "SUPER_ADMIN":
        return
    if user_role != "CARETAKER":
        return

    assigned_raw = current_user.assigned_grounds or []
    if "*" in assigned_raw:
        return

    norm_code = ground_registry.normalize_code(ground_code)
    ground_cfg = ground_registry.get_ground(norm_code)
    if ground_cfg and ground_cfg.linked_ground_codes:
        required_units = {ground_registry.normalize_code(c) for c in ground_cfg.linked_ground_codes}
    elif norm_code == "FULL_7S":
        required_units = {"MCGA", "MCGB"}
    else:
        required_units = {norm_code}

    assigned = {ground_registry.normalize_code(c) for c in assigned_raw}
    if "FULL_7S" in assigned:
        assigned.update({"MCGA", "MCGB"})

    if not required_units.issubset(assigned):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: Caretaker is not assigned to ground '{norm_code}'.",
        )


def require_roles(*allowed_roles: str):
    """Enforces that the authenticated user possesses one of the specified roles.
    SUPER_ADMIN has universal platform bypass across all role guards.
    """
    def role_checker(current_user: UserAuthProfile = Depends(get_current_user)) -> UserAuthProfile:
        user_role = current_user.role.upper().replace(" ", "_")
        normalized_allowed = [r.upper().replace(" ", "_") for r in allowed_roles]

        # SUPER_ADMIN has universal platform access
        if user_role == "SUPER_ADMIN":
            return current_user

        # OWNER and ADMIN are considered equivalent top-tier tenant roles
        if "OWNER" in normalized_allowed and user_role in ("OWNER", "ADMIN"):
            return current_user

        if user_role in normalized_allowed:
            return current_user

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: Role '{current_user.role}' lacks permission for this resource",
        )

    return role_checker
