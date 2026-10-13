"""PitchBox Server Core Configuration."""
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    """Application Settings loaded from environment and .env."""
    
    # Server & Runtime
    ENVIRONMENT: str = Field(default="development")
    PORT: int = Field(default=8000)
    HOST: str = Field(default="0.0.0.0")
    
    # Database
    # Canonical PostgreSQL 16 on local Unix domain socket
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://pitchbox_user@/pitchbox_db?host=/var/run/postgresql"
    )
    DB_POOL_SIZE: int = Field(default=10)
    DB_MAX_OVERFLOW: int = Field(default=5)
    DB_POOL_TIMEOUT: float = Field(default=30.0)
    DB_POOL_RECYCLE: int = Field(default=1800)
    
    # Meta WhatsApp Cloud API
    META_WHATSAPP_TOKEN: str = Field(default="")
    META_PHONE_ID: str = Field(default="")
    META_APP_SECRET: str = Field(default="")
    META_WEBHOOK_VERIFY_TOKEN: str = Field(default="pitchbox_verify_token_secure")
    
    # FinTech & Payments
    PAYMENT_GATEWAY_KEY: str = Field(default="")
    PAYMENT_GATEWAY_SECRET: str = Field(default="")
    PAYMENT_WEBHOOK_SECRET: str = Field(default="")
    PLATFORM_FEE_PAISE: int = Field(default=2000, description="₹20.00 platform fee per hour")
    ADVANCE_TOKEN_PAISE: int = Field(default=10000, description="₹100.00 linear advance per hour")
    
    # AI & Audio Ingress Constraints
    GEMINI_API_KEY: str = Field(default="")
    VOICE_MAX_SECONDS: int = Field(default=20, description="Strict 20-second audio duration ceiling")
    VOICE_MAX_BYTES: int = Field(default=204800, description="Strict 200 KB byte ceiling")
    AI_FALLBACK_CIRCUIT_BREAKER: bool = Field(default=False)
    
    # Offsite Backups & R2
    R2_BUCKET_NAME: str = Field(default="pitchbox-backups")
    R2_ENDPOINT_URL: str = Field(default="")
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
