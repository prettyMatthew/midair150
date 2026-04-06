import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

def _csv_set(name: str, default: str):
    return {x.strip().lower() for x in os.environ.get(name, default).split(",") if x.strip()}

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = "sqlite:///airspotter.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH_MB", "512")) * 1024 * 1024

    UPLOAD_ROOT = BASE_DIR / os.environ.get("UPLOAD_ROOT", "app/static/uploads")
    STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local").lower()  # local or s3
    S3_BUCKET = os.environ.get("S3_BUCKET", "")
    S3_REGION = os.environ.get("S3_REGION", "auto")
    S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL", "")
    S3_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY_ID", "")
    S3_SECRET_ACCESS_KEY = os.environ.get("S3_SECRET_ACCESS_KEY", "")
    S3_PUBLIC_BASE_URL = os.environ.get("S3_PUBLIC_BASE_URL", "")

    ALLOWED_VIDEO_EXTENSIONS = _csv_set("ALLOWED_VIDEO_EXTENSIONS", "mp4,mov,avi,mkv,webm")
    ALLOWED_IMAGE_EXTENSIONS = _csv_set("ALLOWED_IMAGE_EXTENSIONS", "png,jpg,jpeg,webp")
    ALLOWED_AUDIO_EXTENSIONS = _csv_set("ALLOWED_AUDIO_EXTENSIONS", "mp3,wav,ogg,m4a")

    REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    SOCKETIO_MESSAGE_QUEUE = os.environ.get("SOCKETIO_MESSAGE_QUEUE") or os.environ.get("REDIS_URL")
    RATELIMIT_STORAGE_URI = os.environ.get("REDIS_URL", "memory://")
    RATELIMIT_HEADERS_ENABLED = True
    SERVER_NAME = os.environ.get("SERVER_NAME") or None
    PREFERRED_URL_SCHEME = os.environ.get("PREFERRED_URL_SCHEME", "http")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE

    MAIL_ENABLED = os.environ.get("MAIL_ENABLED", "false").lower() == "true"
    MAIL_FROM = os.environ.get("MAIL_FROM", "noreply@airspotter.local")
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USERNAME = os.environ.get("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "true").lower() == "true"
    SECURITY_REQUIRE_EMAIL_VERIFIED = os.environ.get("SECURITY_REQUIRE_EMAIL_VERIFIED", "false").lower() == "true"
