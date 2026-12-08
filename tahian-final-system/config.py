"""Settings. Secrets and machine-specific values come from environment variables or the local .env file (never committed)."""
import os

from dotenv import load_dotenv

# Normally the settings come from ".env". To run against another database without editing ".env", set TAHIAN_ENV_FILE to another
# settings file (for example .env.demo); that file then wins over ".env" (docs/DATABASE-SETUP.md).
load_dotenv(os.environ.get("TAHIAN_ENV_FILE") or None, override=bool(os.environ.get("TAHIAN_ENV_FILE")))


def setting(name, default=""):
    return os.environ.get(name, default).strip()


class Config:
    SECRET_KEY = setting("SECRET_KEY")
    DATABASE_URL = setting("DATABASE_URL")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = setting("SESSION_COOKIE_SECURE", "false").lower() in ("1", "true", "yes", "on")   # true once served over HTTPS
    SESSION_HOURS = int(setting("SESSION_HOURS", "8"))
    SEND_FILE_MAX_AGE_DEFAULT = 86400   # CSS, fonts and images may be cached for a day (links carry the file's change time)

    # Empty = the real Asia/Manila date. Set to 2026-10-28 only for the demonstration data.
    DEMO_DATE = setting("DEMO_DATE")

    # Pickup SMS. "simulation" (the default) records the message but sends nothing.
    SMS_MODE = setting("SMS_MODE", "simulation").lower()
    SMS_SHOP_NAME = setting("SMS_SHOP_NAME") or "Morsons HOME Industries"
    SEMAPHORE_API_KEY = setting("SEMAPHORE_API_KEY")
    SEMAPHORE_SENDER_NAME = setting("SEMAPHORE_SENDER_NAME")
    SMS_ALLOWED_RECIPIENTS = [n.strip() for n in setting("SMS_ALLOWED_RECIPIENTS").split(",") if n.strip()]
    SMS_TIMEOUT_SECONDS = int(setting("SMS_TIMEOUT_SECONDS", "10"))
    SMS_MAX_ATTEMPTS = 3

    # The address printed in job-slip QR codes. Taken from the settings, never from the browser's Host header.
    APP_BASE_URL = setting("APP_BASE_URL", "http://127.0.0.1:5000").rstrip("/")
