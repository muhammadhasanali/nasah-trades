"""Application configuration using Pydantic Settings."""

import json
from typing import Literal

from pydantic import AnyUrl, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file="../../.env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    # --- General ---
    APP_NAME: str = "Nasah Trades"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    FRONTEND_URL: str = Field(default="http://localhost:3000", alias="FRONTEND_URL")
    API_PUBLIC_URL: str = Field(default="http://localhost:8000", alias="API_PUBLIC_URL")

    # List fields - stored as strings, parsed by model_validator
    ALLOWED_ORIGINS_STR: str = Field(default="http://localhost:3000", alias="ALLOWED_ORIGINS")
    TIMEFRAMES_STR: str = Field(default="4h,1d", alias="TIMEFRAMES")
    NEWS_RSS_FEEDS_STR: str = Field(default="", alias="NEWS_RSS_FEEDS")

    
    # --- Database / Redis ---
    DATABASE_URL: AnyUrl
    REDIS_URL: AnyUrl

    # --- Security ---
    SECRET_KEY: str = Field(min_length=32)
    ACCESS_TOKEN_TTL_MINUTES: int = Field(default=15, ge=1, le=1440)
    REFRESH_TOKEN_TTL_DAYS: int = Field(default=30, ge=1, le=365)
    COOKIE_DOMAIN: str | None = None
    COOKIE_SECURE: bool = True
    PASSWORD_MIN_LENGTH: int = Field(default=10, ge=1, le=128)
    RATE_LIMIT_DEFAULT: str = Field(default="100/minute")
    RATE_LIMIT_AUTH: str = Field(default="10/minute")
    RATE_LIMIT_CHAT: str = Field(default="20/minute")

    # --- LLM ---
    LLM_PROVIDER_TYPE: Literal["openai_compatible", "anthropic"] = "openai_compatible"
    LLM_BASE_URL: AnyUrl = Field(default="https://api.openai.com/v1")
    LLM_API_KEY: str = Field(default="")
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TIMEOUT_SECONDS: int = Field(default=60, ge=1, le=300)
    LLM_MAX_TOKENS: int = Field(default=1200, ge=1, le=16000)
    LLM_TEMPERATURE: float = Field(default=0.2, ge=0.0, le=2.0)
    LLM_FAST_BASE_URL: AnyUrl | None = None
    LLM_FAST_API_KEY: str | None = None
    LLM_FAST_MODEL: str | None = None
    LLM_FAST_PROVIDER_TYPE: Literal["openai_compatible", "anthropic"] = "openai_compatible"
    LLM_FALLBACK_BASE_URL: AnyUrl | None = None
    LLM_FALLBACK_API_KEY: str | None = None
    LLM_FALLBACK_MODEL: str | None = None
    LLM_FALLBACK_PROVIDER_TYPE: Literal["openai_compatible", "anthropic"] = "openai_compatible"

    # --- Market data ---
    EXCHANGE_ID: str = Field(default="binance")
    QUOTE_CURRENCY: str = Field(default="USDT")
    SUPPORTED_COINS_TOP_N: int = Field(default=50, ge=1, le=1000)
    FEE_RATE: float = Field(default=0.001, ge=0.0, le=1.0)
    SLIPPAGE_RATE: float = Field(default=0.0005, ge=0.0, le=1.0)

    # --- News / sentiment ---
    CRYPTOPANIC_API_KEY: str | None = None
    SENTIMENT_BACKEND: Literal["finbert", "llm"] = "finbert"
    FEAR_GREED_URL: AnyUrl = Field(default="https://api.alternative.me/fng/")
    ONCHAIN_PROVIDER: Literal["none", "defillama", "custom"] = "none"
    ONCHAIN_API_KEY: str | None = None
    MACRO_CALENDAR_URL: AnyUrl | None = None

    # --- Notifications ---
    SMTP_HOST: str | None = None
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str = "Nasah Trades <no-reply@example.com>"
    TELEGRAM_BOT_TOKEN: str | None = None
    TELEGRAM_BOT_USERNAME: str | None = None
    VAPID_PUBLIC_KEY: str | None = None
    VAPID_PRIVATE_KEY: str | None = None
    VAPID_SUBJECT: str = "mailto:admin@example.com"

    # --- Signal engine ---
    SCAN_INTERVAL_MINUTES: int = Field(default=15, ge=1, le=1440)
    MIN_CONFIDENCE_ALERT: int = Field(default=70, ge=0, le=100)
    MIN_CONFIDENCE_WATCH: int = Field(default=50, ge=0, le=99)
    SIGNAL_EXPIRY_HOURS_4H: int = Field(default=48, ge=1, le=168)
    SIGNAL_EXPIRY_HOURS_1D: int = Field(default=120, ge=1, le=336)
    WEIGHT_TECHNICAL: int = Field(default=40, ge=0, le=100)
    WEIGHT_REGIME: int = Field(default=25, ge=0, le=100)
    WEIGHT_SENTIMENT: int = Field(default=20, ge=0, le=100)
    WEIGHT_ONCHAIN: int = Field(default=15, ge=0, le=100)

    # Parsed list fields (populated by model_validator)
    allowed_origins: list[str] = []
    timeframes: list[str] = []
    news_rss_feeds: list[str] = []

    @model_validator(mode="after")
    def initialize_parsed_fields(self) -> "Settings":
        """Parse list fields after initialization."""
        # Parse ALLOWED_ORIGINS
        self.allowed_origins = self._parse_list_field(
            self.ALLOWED_ORIGINS_STR, ["http://localhost:3000"]
        )
        # Parse TIMEFRAMES
        self.timeframes = self._parse_list_field(
            self.TIMEFRAMES_STR, ["4h", "1d"]
        )
        # Parse NEWS_RSS_FEEDS
        self.news_rss_feeds = self._parse_list_field(
            self.NEWS_RSS_FEEDS_STR, []
        )

        # Check SECRET_KEY placeholder
        if self.SECRET_KEY == "change_me_min_32_chars_random":
            raise ValueError("SECRET_KEY must be changed from the default placeholder value")

        # Fail-fast: DEBUG=True in production is not allowed
        if self.ENVIRONMENT == "production" and self.DEBUG is True:
            raise ValueError("DEBUG must be False when ENVIRONMENT is production")

        return self

    @classmethod
    def _parse_list_field(cls, value: str, default: list[str]) -> list[str]:
        """Parse a value as JSON array or comma-separated string."""
        val = value.strip()
        if not val:
            return default
        # Try JSON array first
        try:
            parsed = json.loads(val)
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            pass
        # Fall back to comma-separated
        return [s.strip() for s in val.split(",") if s.strip()]

    @property
    def ALLOWED_ORIGINS(self) -> list[str]:
        return self.allowed_origins or ["http://localhost:3000"]

    @property
    def TIMEFRAMES(self) -> list[str]:
        return self.timeframes or ["4h", "1d"]

    @property
    def NEWS_RSS_FEEDS(self) -> list[str]:
        return self.news_rss_feeds or []


settings = Settings()  # type: ignore[call-instantiation]  # Settings loads from env