"""PitchBox Core Configuration Module.

Manages application settings loaded from environment variables and .env files,
enforcing type safety and default connection parameters for PostgreSQL 16
over local Unix domain socket with test overrides.
"""
import uuid
from typing import Any

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_TURF_ID: uuid.UUID = uuid.UUID("11111111-2222-3333-4444-555555555555")
DEFAULT_TURF_ID_STR: str = "11111111-2222-3333-4444-555555555555"
CURRENT_TERMS_VERSION: str = "2026-12-v2"


_DEFAULT_JWT_SECRETS = {
    "",
    "pitchbox_super_secret_jwt_key_at_least_32_bytes_long_123456",
    "dev_insecure_secret_key_pitchbox",
    "changeme",
    "secret",
}

_DEFAULT_SECRET_KEYS = {
    "",
    "dev_insecure_secret_key_pitchbox",
    "changeme",
    "secret",
}

_DEFAULT_META_APP_SECRETS = {
    "",
    "changeme",
    "secret",
}

_DEFAULT_META_VERIFY_TOKENS = {
    "",
    "pitchbox_verify_token_secure",
    "changeme",
    "secret",
}

_DEFAULT_PAYMENT_SECRETS = {
    "",
    "test_payment_secret_123",
    "changeme",
    "secret",
}


class Settings(BaseSettings):
    """Application Settings for PitchBox Backend."""

    # Server & Environment
    ENVIRONMENT: str = Field(
        default="production",
        description="Operating environment: local, development, test, or production",
    )
    PORT: int = Field(default=8000, description="Service listening port")
    HOST: str = Field(default="0.0.0.0", description="Service bind interface")
    BASE_URL: str = Field(default="http://localhost:8000", description="Base application URL")
    PORTAL_BASE_URL: str = Field(
        default="https://boxmypitch.in",
        description="Public HTTPS origin for Consumer Web Portal return_url redirects",
    )
    CORS_ORIGINS: list[str] = Field(
        default=[
            "https://boxmypitch.in",
            "https://www.boxmypitch.in",
            "https://app.boxmypitch.in",
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5173",
        ],
        description="Explicit list of allowed CORS origins",
    )
    SECRET_KEY: str = Field(
        default="dev_insecure_secret_key_pitchbox",
        description="Application secret key",
    )

    # JWT Authentication & RBAC Configuration
    JWT_SECRET: str = Field(
        default="pitchbox_super_secret_jwt_key_at_least_32_bytes_long_123456",
        validation_alias=AliasChoices("JWT_SECRET", "AUTH_JWT_SECRET"),
        description="Cryptographic secret key for signing JWT tokens",
    )
    JWT_ALGORITHM: str = Field(default="HS256", description="JWT signing algorithm")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=480,
        description="Access token expiration in minutes (8-hour shift session)",
    )
    CURRENT_TERMS_VERSION: str = Field(
        default=CURRENT_TERMS_VERSION,
        description="Active electronic Terms & Partner Agreement version identifier",
    )
    SUPER_ADMIN_MOBILE: str | None = Field(
        default=None,
        description="Bootstrap super admin mobile number (E.164 or 10-digit format)",
    )
    SUPER_ADMIN_PASSWORD: str | None = Field(
        default=None,
        description="Bootstrap super admin plaintext password for initial seeding",
    )

    # Database Configuration
    # Canonical PostgreSQL 16 on local Unix domain socket (/var/run/postgresql)
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://pitchbox_user@/pitchbox_db?host=/var/run/postgresql",
        description="Async database connection URL",
    )
    TEST_DATABASE_URL: str = Field(
        default="sqlite+aiosqlite:///:memory:",
        description="Fallback in-memory SQLite connection URL for test suites",
    )
    DB_POOL_SIZE: int = Field(default=10, description="SQLAlchemy connection pool size")
    DB_MAX_OVERFLOW: int = Field(default=5, description="Maximum overflow connections")
    DB_POOL_TIMEOUT: float = Field(default=30.0, description="Pool timeout in seconds")
    DB_POOL_RECYCLE: int = Field(default=1800, description="Connection recycle interval in seconds")

    # Slot FSM & Reservation Parameters
    # Standard 10-minute (600s) atomic hold expiration ceiling
    HOLD_DURATION_MINUTES: int = Field(
        default=10,
        description="Hold duration window in minutes before automatic release",
    )
    CANONICAL_HOLD_SECONDS: int = Field(
        default=600,
        description="Canonical duration in seconds for slot hold expiration (600s / 10m)",
    )

    # FinTech & Token Parameters
    ADVANCE_TOKEN_PAISE: int = Field(
        default=10000,
        description="Linear micro-advance token per hour booked (₹100 = 10000 paise)",
    )
    PLATFORM_FEE_PAISE: int = Field(
        default=2000,
        description="PitchBox platform fee per hour booked (₹20 = 2000 paise)",
    )
    OWNER_SHARE_PAISE: int = Field(
        default=8000,
        description="Venue owner share per hour booked (₹80 = 8000 paise)",
    )
    PAYMENT_GATEWAY_WEBHOOK_SECRET: str = Field(
        default="test_payment_secret_123",
        validation_alias=AliasChoices("PAYMENT_GATEWAY_WEBHOOK_SECRET", "PAYMENT_WEBHOOK_SECRET"),
        description="Secret key for verifying payment gateway HMAC-SHA256 signatures",
    )
    PAYMENT_WEBHOOK_SECRET: str = Field(
        default="test_payment_secret_123",
        description="Secret key for verifying payment gateway HMAC-SHA256 signatures",
    )
    UPI_VPA: str = Field(
        default="pitchbox.venue@icici",
        validation_alias=AliasChoices("UPI_VPA", "UPI_MERCHANT_VPA"),
        description="Default UPI Virtual Payment Address",
    )
    UPI_PAYEE_NAME: str = Field(
        default="PitchBox Turf",
        validation_alias=AliasChoices("UPI_PAYEE_NAME", "UPI_MERCHANT_NAME"),
        description="Default UPI Merchant / Payee Name",
    )

    # WhatsApp Cloud API & Security
    META_WHATSAPP_TOKEN: str = Field(
        default="",
        validation_alias=AliasChoices("META_WHATSAPP_TOKEN", "WHATSAPP_ACCESS_TOKEN"),
        description="Meta WhatsApp Cloud API Bearer Token",
    )
    META_PHONE_ID: str = Field(
        default="",
        validation_alias=AliasChoices("META_PHONE_ID", "META_PHONE_NUMBER_ID", "WHATSAPP_PHONE_NUMBER_ID"),
        description="WhatsApp Business Phone Number ID",
    )
    META_TEST_PHONE_NUMBER_ID: str = Field(
        default="",
        description="Meta WhatsApp Test Phone Number ID for sandbox/demo routing",
    )
    META_APP_SECRET: str = Field(default="", description="Meta App Secret for HMAC-SHA256 signature verification")
    META_WEBHOOK_VERIFY_TOKEN: str = Field(
        default="pitchbox_verify_token_secure",
        validation_alias=AliasChoices("META_WEBHOOK_VERIFY_TOKEN", "META_VERIFY_TOKEN", "WHATSAPP_VERIFY_TOKEN"),
        description="Webhook subscription handshake verification token",
    )
    META_VERIFY_TOKEN: str = Field(
        default="pitchbox_verify_token_secure",
        validation_alias=AliasChoices("META_VERIFY_TOKEN", "META_WEBHOOK_VERIFY_TOKEN", "WHATSAPP_VERIFY_TOKEN"),
        description="Meta Webhook subscription handshake verification token",
    )
    WABA_ENCRYPTION_KEY: str = Field(
        default="",
        description="Symmetric key material for encrypting tenant WABA access tokens at rest",
    )

    @property
    def WHATSAPP_ACCESS_TOKEN(self) -> str:
        """Alias for META_WHATSAPP_TOKEN."""
        return self.META_WHATSAPP_TOKEN

    @property
    def META_PHONE_NUMBER_ID(self) -> str:
        """Alias for META_PHONE_ID."""
        return self.META_PHONE_ID

    # AI & Audio Ingress Constraints
    GEMINI_API_KEY: str = Field(default="", description="Google Gemini API key for audio note transcription")
    VOICE_MAX_SECONDS: int = Field(default=20, description="Max audio note duration in seconds")
    VOICE_MAX_BYTES: int = Field(default=204800, description="Max audio note byte cap (200 KB)")

    # Offsite Backups
    R2_BUCKET_NAME: str = Field(default="pitchbox-backups", description="Cloudflare R2 backup bucket name")
    R2_ENDPOINT_URL: str | None = Field(default=None, description="Cloudflare R2 S3 API endpoint URL")

    # Cashfree Payments Configuration
    CASHFREE_ENV: str = Field(
        default="sandbox",
        description="Cashfree operating environment: sandbox or production",
    )
    CASHFREE_APP_ID: str = Field(
        default="",
        description="Cashfree App ID (Client ID)",
    )
    CASHFREE_SECRET_KEY: str = Field(
        default="",
        description="Cashfree Secret Key (Client Secret)",
    )
    CASHFREE_SANDBOX_APP_ID: str = Field(
        default="",
        description="Cashfree Sandbox App ID (Client ID)",
    )
    CASHFREE_SANDBOX_SECRET_KEY: str = Field(
        default="",
        description="Cashfree Sandbox Secret Key (Client Secret)",
    )
    CASHFREE_LIVE_APP_ID: str = Field(
        default="",
        description="Cashfree Production/Live App ID (Client ID)",
    )
    CASHFREE_LIVE_SECRET_KEY: str = Field(
        default="",
        description="Cashfree Production/Live Secret Key (Client Secret)",
    )
    CASHFREE_API_VERSION: str = Field(
        default="2026-01-01",
        description="Cashfree Payment Gateway API version",
    )

    @property
    def cashfree_base_url(self) -> str:
        """Returns base URL for Cashfree PG API based on CASHFREE_ENV."""
        if (self.CASHFREE_ENV or "").strip().lower() == "production":
            return "https://api.cashfree.com/pg"
        return "https://sandbox.cashfree.com/pg"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Any) -> list[str]:
        if isinstance(v, str):
            raw = v.strip()
            if not raw:
                return []
            if raw.startswith("["):
                import json
                parsed = json.loads(raw)
                return [str(o).strip() for o in parsed if str(o).strip()]
            return [o.strip() for o in raw.split(",") if o.strip()]
        if isinstance(v, list):
            return [str(o).strip() for o in v if str(o).strip()]
        return v

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """Rejects default, weak, or empty cryptographic secrets outside development/test/local."""
        env = (self.ENVIRONMENT or "").strip().lower()
        if env not in ("development", "test", "local"):
            jwt_val = (self.JWT_SECRET or "").strip()
            if jwt_val in _DEFAULT_JWT_SECRETS or len(jwt_val) < 32:
                raise ValueError(
                    "JWT_SECRET must be set to a strong non-default value (>= 32 chars) in non-development environments."
                )

            pay_val = (self.PAYMENT_GATEWAY_WEBHOOK_SECRET or "").strip()
            if pay_val in _DEFAULT_PAYMENT_SECRETS or len(pay_val) < 16:
                raise ValueError(
                    "PAYMENT_GATEWAY_WEBHOOK_SECRET must be set to a strong non-default value (>= 16 chars) in non-development environments."
                )

            meta_val = (self.META_APP_SECRET or "").strip()
            if not meta_val:
                raise ValueError(
                    "META_APP_SECRET must be configured in non-development environments."
                )

            if "*" in self.CORS_ORIGINS:
                raise ValueError(
                    "CORS_ORIGINS cannot contain wildcard '*' when allow_credentials=True in non-development environments."
                )

            if not (self.PORTAL_BASE_URL or "").strip().lower().startswith("https://"):
                raise ValueError(
                    "PORTAL_BASE_URL must use HTTPS in non-development environments."
                )

            cf_env = (self.CASHFREE_ENV or "sandbox").strip().lower()
            if cf_env == "production":
                cf_app = (self.CASHFREE_LIVE_APP_ID or self.CASHFREE_APP_ID or "").strip()
                cf_sec = (self.CASHFREE_LIVE_SECRET_KEY or self.CASHFREE_SECRET_KEY or "").strip()
                if not cf_app or not cf_sec:
                    raise ValueError(
                        "CASHFREE_APP_ID and CASHFREE_SECRET_KEY (or CASHFREE_LIVE_APP_ID and CASHFREE_LIVE_SECRET_KEY) must be configured when CASHFREE_ENV is 'production'."
                    )
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
