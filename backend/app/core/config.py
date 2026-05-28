from pydantic_settings import BaseSettings
from typing import List, Optional
from functools import lru_cache


class Settings(BaseSettings):
    # ─── Application ──────────────────────────────────────────────────────────
    APP_NAME: str = "MeetMind"
    APP_ENV: str = "development"
    SECRET_KEY: str
    ALLOWED_ORIGINS: list[str] = [
        "https://automatic-halibut-v9545xqwxp73xqg7-3000.app.github.dev",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    DEBUG: bool = False
    API_V1_STR: str = "/api/v1"

    @property
    def cors_origins(self) -> List[str]:
       return self.ALLOWED_ORIGINS

    # ─── Database ─────────────────────────────────────────────────────────────
    DATABASE_URL: str
    SYNC_DATABASE_URL: str

    # ─── Redis ────────────────────────────────────────────────────────────────
    REDIS_URL: str
    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: str

    # ─── OpenAI ───────────────────────────────────────────────────────────────
    OPENAI_API_KEY: str
    OPENAI_MODEL: str = "gpt-4o"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-large"

    # ─── Google OAuth ─────────────────────────────────────────────────────────
    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str
    GOOGLE_REDIRECT_URI: str

    # ─── JWT ──────────────────────────────────────────────────────────────────
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # ─── Stripe ───────────────────────────────────────────────────────────────
    STRIPE_SECRET_KEY: str = ""
    STRIPE_PUBLISHABLE_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_PRO_PRICE_ID: str = ""
    STRIPE_ENTERPRISE_PRICE_ID: str = ""

    # ─── Slack ────────────────────────────────────────────────────────────────
    SLACK_BOT_TOKEN: str = ""
    SLACK_SIGNING_SECRET: str = ""

    # ─── Jira ─────────────────────────────────────────────────────────────────
    JIRA_BASE_URL: str = ""
    JIRA_EMAIL: str = ""
    JIRA_API_TOKEN: str = ""

    # ─── Notion ───────────────────────────────────────────────────────────────
    NOTION_API_KEY: str = ""

    # ─── GitHub ───────────────────────────────────────────────────────────────
    GITHUB_TOKEN: str = ""

    # ─── Email ────────────────────────────────────────────────────────────────
    SMTP_HOST: str = "smtp.sendgrid.net"
    SMTP_PORT: int = 587
    SMTP_USER: str = "apikey"
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = "noreply@meetmind.ai"

    # ─── Storage ──────────────────────────────────────────────────────────────
    STORAGE_BACKEND: str = "local"
    STORAGE_LOCAL_PATH: str = "/app/storage"
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_S3_BUCKET: Optional[str] = None
    AWS_REGION: str = "us-east-1"

    # ─── Monitoring ───────────────────────────────────────────────────────────
    SENTRY_DSN: str = ""
    LOG_LEVEL: str = "INFO"

    # ─── Subscription Tiers ───────────────────────────────────────────────────
    FREE_TIER_MEETING_MINUTES: int = 300       # 5 hours/month
    FREE_TIER_MAX_MEETINGS: int = 10
    PRO_TIER_MEETING_MINUTES: int = 6000       # 100 hours/month
    PRO_TIER_MAX_MEETINGS: int = 200
    ENTERPRISE_TIER_MEETING_MINUTES: int = -1  # Unlimited
    ENTERPRISE_TIER_MAX_MEETINGS: int = -1     # Unlimited

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
