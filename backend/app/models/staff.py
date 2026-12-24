"""PitchBox Multi-Tenant Staff & User Authentication Schemas."""
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

UserRole = Literal["SUPER_ADMIN", "OWNER", "MANAGER", "CARETAKER"]


class UserAuthProfile(BaseModel):
    id: str
    name: str
    mobile: str
    role: str
    assigned_grounds: list[str] = Field(default_factory=list)
    permissions: dict[str, bool] = Field(default_factory=dict)
    status: str = "Active"
    last_active: str | None = None
    customer_id: str = "cust_demo_001"
    turf_id: str | None = None
    is_demo: bool = False
    must_reset_password: bool = False
    terms_accepted_at: str | None = None
    terms_version: str | None = None


class StaffUserRecord(BaseModel):
    id: str
    name: str
    mobile: str
    role: str
    assigned_grounds: list[str] = Field(default_factory=list)
    permissions: dict[str, bool] = Field(default_factory=dict)
    status: str = "Active"
    last_active: str = "Just now"
    hashed_password: str
    customer_id: str = "cust_demo_001"
    turf_id: str | None = None
    is_demo: bool = False
    must_reset_password: bool = False
    terms_accepted_at: str | None = None
    terms_version: str | None = None
    terms_accepted_ip: str | None = None
    terms_accepted_ua: str | None = None


class StaffUserPublic(BaseModel):
    id: str
    name: str
    mobile: str
    role: str
    assigned_grounds: list[str] = Field(default_factory=list)
    permissions: dict[str, bool] = Field(default_factory=dict)
    status: str = "Active"
    last_active: str = "Just now"
    customer_id: str = "cust_demo_001"
    turf_id: str | None = None
    is_demo: bool = False
    must_reset_password: bool = False


class StaffUserUpsertRequest(BaseModel):
    """Strict Pydantic schema for creating or updating staff accounts.
    Forbids extra fields (e.g. hashed_password) and restricts role to valid staff roles.
    """
    model_config = ConfigDict(extra="forbid")

    id: str | None = Field(default=None, max_length=64)
    name: str = Field(..., min_length=1, max_length=100)
    mobile: str = Field(..., min_length=7, max_length=20)
    role: UserRole = "CARETAKER"
    assigned_grounds: list[str] = Field(default_factory=lambda: ["MCGA"])
    permissions: dict[str, bool] = Field(default_factory=dict)
    status: Literal["Active", "Suspended"] = "Active"
    password: str | None = Field(default=None, min_length=6, max_length=128)
    customer_id: str | None = None
    turf_id: str | None = None
    is_demo: bool = False
    must_reset_password: bool = False

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, v: Any) -> Any:
        if isinstance(v, str):
            return v.strip().upper()
        return v
