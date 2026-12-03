"""Settings for TahiAN. Every secret or machine-specific value comes from environment
variables (or a local .env file that is never committed)."""
import os
from dotenv import load_dotenv

load_dotenv()  # reads the .env file in the project folder, if there is one


def env_flag(name, default=False):
    """Read a true/false setting such as SESSION_COOKIE_SECURE=true."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


class Config:
    # Required: a long random text used to sign the login cookie.
    SECRET_KEY = os.environ.get("SECRET_KEY", "")

    # Required: where PostgreSQL is, for example
    # postgresql://tahian_app:password@localhost:5432/tahian_db
    DATABASE_URL = os.environ.get("DATABASE_URL", "")

    # Login cookie settings. Set SESSION_COOKIE_SECURE=true once the site uses HTTPS.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = env_flag("SESSION_COOKIE_SECURE", False)
    SESSION_HOURS = int(os.environ.get("SESSION_HOURS", "8"))

    # Normal operation uses the real Asia/Manila date. For the fixed demonstration data
    # you may set DEMO_DATE=2026-10-28. Leave it empty in real use.
    DEMO_DATE = os.environ.get("DEMO_DATE", "").strip()

    # Browsers may keep static files (CSS, fonts, images) for a day. The file's change
    # time is added to the link, so a changed file is downloaded again.
    SEND_FILE_MAX_AGE_DEFAULT = 86400
