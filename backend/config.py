"""
Configuration management for Review Pulse backend.
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    supabase_url: str
    supabase_anon_key: str
    supabase_service_key: str

    # Google OAuth
    google_client_id: str
    google_client_secret: str
    google_redirect_uri: str

    # OpenAI
    openai_api_key: str

    # Email
    resend_api_key: str
    from_email: str = "reviews@reviewpulse.app"

    # Stripe
    stripe_secret_key: str
    stripe_webhook_secret: str
    stripe_price_starter: Optional[str] = None
    stripe_price_pro: Optional[str] = None
    stripe_price_enterprise: Optional[str] = None

    # App
    app_url: str = "http://localhost:3000"
    api_url: str = "http://localhost:8000"

    # Security
    secret_key: str = "your-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # Google API
    google_scopes: list = [
        "https://www.googleapis.com/auth/business.manage",
        "https://www.googleapis.com/auth/userinfo.email",
        "https://www.googleapis.com/auth/userinfo.profile",
        "openid"
    ]

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
