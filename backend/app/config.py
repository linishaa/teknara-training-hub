import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY") or os.urandom(32).hex()
    BASE_DIR = Path(__file__).resolve().parent.parent

    # Uses PostgreSQL when DATABASE_URL is set; falls back to local SQLite in dev for quick local preview
    _default_sqlite = f"sqlite:///{(BASE_DIR / 'teknara_dev.db').as_posix()}"
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or _default_sqlite
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {}
        if SQLALCHEMY_DATABASE_URI.startswith("sqlite")
        else {"pool_pre_ping": True, "pool_recycle": 300}
    )

    # Cookie & Session Security
    SESSION_COOKIE_NAME = "teknara_session"
    CSRF_COOKIE_NAME = "teknara_csrf"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")
    SESSION_TTL_HOURS = int(os.environ.get("SESSION_TTL_HOURS", "12"))

    # Application URLs & CORS
    APP_BASE_URL = os.environ.get("APP_BASE_URL", "http://localhost:5173").rstrip("/")
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",")
        if origin.strip()
    ]

    # Private File Storage: "local" (default) or "s3" (Cloudflare R2 / AWS S3)
    STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local").lower()
    UPLOAD_STORAGE_DIR = str(
        Path(os.environ.get("UPLOAD_STORAGE_DIR", str(BASE_DIR / "private_storage"))).resolve()
    )
    S3_BUCKET = os.environ.get("S3_BUCKET", "")
    S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL", "")
    S3_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY_ID", "")
    S3_SECRET_ACCESS_KEY = os.environ.get("S3_SECRET_ACCESS_KEY", "")
    S3_REGION = os.environ.get("S3_REGION", "auto")

    MAX_UPLOAD_SIZE_MB = int(os.environ.get("MAX_UPLOAD_SIZE_MB", "25"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_SIZE_MB * 1024 * 1024

    # Default SMTP Configuration (can be overridden in AppSetting table)
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USERNAME = os.environ.get("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "true").lower() == "true"
    SMTP_FROM_EMAIL = os.environ.get("SMTP_FROM_EMAIL", "noreply@teknara.local")
    SMTP_FROM_NAME = os.environ.get("SMTP_FROM_NAME", "Teknara Training Hub")

    # Rate Limiting Defaults
    RATE_LIMIT_AUTH_PER_MIN = int(os.environ.get("RATE_LIMIT_AUTH_PER_MIN", "15"))
    RATE_LIMIT_PUBLIC_TOKEN_PER_MIN = int(os.environ.get("RATE_LIMIT_PUBLIC_TOKEN_PER_MIN", "20"))


class TestingConfig(Config):
    TESTING = True
    STORAGE_BACKEND = "local"
    SQLALCHEMY_DATABASE_URI = os.environ.get("TEST_DATABASE_URL", "sqlite:///:memory:")
    SESSION_COOKIE_SECURE = False
    SQLALCHEMY_ENGINE_OPTIONS = {}
