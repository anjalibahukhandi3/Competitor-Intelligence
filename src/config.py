from urllib.parse import urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.core.provider_policy import is_api_key_configured, is_sender_configured

#: ENV values treated as local development; anything else gets production rules.
DEVELOPMENT_ENVS = frozenset({"development", "dev", "local"})


class BaseAppSettings(BaseSettings):
    """Shared base settings class that reads from .env."""
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

class DatabaseSettings(BaseAppSettings):
    """Database configuration variables."""
    url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/competitor_intel",
        alias="DATABASE_URL"
    )
    pool_size: int = Field(default=20, alias="DB_POOL_SIZE")
    max_overflow: int = Field(default=10, alias="DB_MAX_OVERFLOW")
    pool_timeout: float = Field(default=30.0, alias="DB_POOL_TIMEOUT")
    pool_recycle: int = Field(default=1800, alias="DB_POOL_RECYCLE")

class SecuritySettings(BaseAppSettings):
    """Security configuration variables (JWT)."""
    secret_key: str = Field(default="development_only_change_this_jwt_secret_key", alias="JWT_SECRET_KEY")
    algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, alias="ACCESS_TOKEN_EXPIRE_MINUTES")

class RedisSettings(BaseAppSettings):
    """Redis cache and broker configuration variables."""
    url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

class AISettings(BaseAppSettings):
    """Google Gemini & Agent configuration variables."""
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-3.6-flash", alias="GEMINI_MODEL")
    gemini_fallback_model: str = Field(
        default="gemini-3.6-flash,gemini-3.5-flash-lite",
        alias="GEMINI_FALLBACK_MODEL",
        description="Models asked in turn when GEMINI_MODEL is overloaded or used up for the day; empty for none",
    )
    gemini_timeout_seconds: float = Field(default=120.0, gt=0, alias="GEMINI_TIMEOUT_SECONDS")
    gemini_requests_per_minute: int = Field(
        default=5,
        ge=0,
        alias="GEMINI_REQUESTS_PER_MINUTE",
        description="Calls each process may start in a minute; 0 means no limit",
    )
    agent_temperature: float = Field(default=0.2, alias="AGENT_TEMPERATURE")

class ExternalApiSettings(BaseAppSettings):
    """APIs for intelligence gathering."""
    tavily_api_key: str | None = Field(default=None, alias="TAVILY_API_KEY")
    firecrawl_api_key: str | None = Field(default=None, alias="FIRECRAWL_API_KEY")
    resend_api_key: str | None = Field(default=None, alias="RESEND_API_KEY")
    sender_email: str = Field(default="alerts@yourdomain.com", alias="SENDER_EMAIL")
    whatsapp_access_token: str | None = Field(default=None, alias="WHATSAPP_ACCESS_TOKEN")
    whatsapp_phone_number_id: str | None = Field(default=None, alias="WHATSAPP_PHONE_NUMBER_ID")
    whatsapp_template_name: str = Field(default="competitor_alert", alias="WHATSAPP_TEMPLATE_NAME")
    whatsapp_template_language: str = Field(default="en", alias="WHATSAPP_TEMPLATE_LANGUAGE")
    whatsapp_api_version: str = Field(default="v23.0", alias="WHATSAPP_API_VERSION")

class ErrorAlertSettings(BaseAppSettings):
    """Where errors are reported, so that someone hears about them."""
    sentry_dsn: str | None = Field(default=None, alias="SENTRY_DSN")


class UsageSettings(BaseAppSettings):
    """What one account may use, to keep the bills of outside services in check. 0 means no limit."""
    max_competitors: int = Field(default=10, ge=0, alias="MAX_COMPETITORS_PER_USER")
    reports_per_day: int = Field(default=10, ge=0, alias="REPORTS_PER_DAY")
    reports_per_day_total: int = Field(
        default=100,
        ge=0,
        alias="REPORTS_PER_DAY_TOTAL",
        description="Reports that all accounts together may start by hand in a day",
    )
    website_checks_per_day: int = Field(default=40, ge=0, alias="WEBSITE_CHECKS_PER_DAY")
    evidence_checks_per_day: int = Field(default=20, ge=0, alias="EVIDENCE_CHECKS_PER_DAY")
    questions_per_day: int = Field(default=50, ge=0, alias="QUESTIONS_PER_DAY")
    test_alerts_per_day: int = Field(default=20, ge=0, alias="TEST_ALERTS_PER_DAY")
    weekly_reports: bool = Field(
        default=True,
        alias="WEEKLY_REPORTS",
        description="Make a report for every active competitor each Monday",
    )

class Settings(BaseAppSettings):
    """Master Application Settings combining child subgroups."""
    project_name: str = Field(default="Competitor Intelligence AI Agent", alias="PROJECT_NAME")
    env: str = Field(default="development", alias="ENV")
    debug: bool = Field(default=True, alias="DEBUG")
    port: int = Field(default=8000, alias="PORT")
    app_url: str = Field(
        default="http://localhost:3000",
        alias="APP_URL",
        description="Address of the website, used for links in alerts",
    )
    cors_allowed_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        alias="CORS_ALLOWED_ORIGINS",
    )
    require_email_verification: bool | None = Field(
        default=None,
        alias="REQUIRE_EMAIL_VERIFICATION",
        description="Whether new users must confirm their email address; on by default outside development",
    )
    
    # Subgroup configurations instantiated on demand
    db: DatabaseSettings = Field(default_factory=DatabaseSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    ai: AISettings = Field(default_factory=AISettings)
    external: ExternalApiSettings = Field(default_factory=ExternalApiSettings)
    error_alerts: ErrorAlertSettings = Field(default_factory=ErrorAlertSettings)
    usage: UsageSettings = Field(default_factory=UsageSettings)

    @property
    def is_development(self) -> bool:
        return self.env.lower() in DEVELOPMENT_ENVS

    @property
    def email_verification_required(self) -> bool:
        if self.require_email_verification is None:
            return not self.is_development
        return self.require_email_verification

    @property
    def missing_service_keys(self) -> list[str]:
        """Names of the keys without which checks and reports cannot work."""
        keys = {
            "GEMINI_API_KEY": self.ai.gemini_api_key,
            "FIRECRAWL_API_KEY": self.external.firecrawl_api_key,
            "TAVILY_API_KEY": self.external.tavily_api_key,
        }
        return [name for name, key in keys.items() if not is_api_key_configured(key)]

    @property
    def allowed_origins(self) -> list[str]:
        """Addresses of the websites that may call the API from a browser."""
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_deployment_secrets(self):
        """Reject unsafe configuration when running outside development."""
        if not self.is_development:
            key = self.security.secret_key
            lowered_key = key.strip().lower()
            if (
                len(key) < 32
                or any(
                    marker in lowered_key
                    for marker in (
                        "change_this",
                        "placeholder",
                        "your_",
                        "development",
                        "local_",
                        "replace",
                        "example",
                    )
                )
            ):
                raise ValueError("JWT_SECRET_KEY must be a unique secret of at least 32 characters outside development")
            if self.debug:
                raise ValueError("DEBUG must be false outside development")
            if self.security.algorithm != "HS256":
                raise ValueError("JWT_ALGORITHM must be HS256")
            if self.security.access_token_expire_minutes <= 0:
                raise ValueError("ACCESS_TOKEN_EXPIRE_MINUTES must be positive")

            origins = self.allowed_origins
            if not origins or "*" in origins:
                raise ValueError("CORS_ALLOWED_ORIGINS must list explicit production origins")
            for origin in origins:
                parsed = urlsplit(origin)
                if parsed.scheme != "https" or not parsed.netloc or parsed.path not in {"", "/"}:
                    raise ValueError("Production CORS origins must be HTTPS origins without paths")

            if self.email_verification_required and not (
                is_api_key_configured(self.external.resend_api_key)
                and is_sender_configured(self.external.sender_email)
            ):
                # Otherwise sign-up seems to work, but nobody can ever sign in.
                raise ValueError(
                    "New users confirm their address by email, so set RESEND_API_KEY and SENDER_EMAIL, "
                    "or set REQUIRE_EMAIL_VERIFICATION=false for a private trial"
                )
        return self

settings = Settings()


