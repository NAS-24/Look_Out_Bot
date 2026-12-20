"""
Look Out - Central Configuration
Stores all application limits, constants, and settings.
"""
import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Load .env from project root if present (platform env vars take precedence).
ENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(dotenv_path=ENV_PATH, override=False)


def _get_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid integer for {name}: {raw!r}") from exc


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid float for {name}: {raw!r}") from exc


# 1. Environment & Auth / Telegram Settings
APP_ENV = (
    os.getenv("APP_ENV")
    or os.getenv("ENVIRONMENT")
    or os.getenv("ENV")
    or "development"
).strip().lower()
IS_PRODUCTION = APP_ENV == "production"

AUTH_SECRET_KEY = (os.getenv("AUTH_SECRET_KEY") or "").strip() or None
GROQ_API_KEY = (os.getenv("GROQ_API_KEY") or "").strip() or None
TELEGRAM_BOT_TOKEN = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip() or None
TELEGRAM_BOT_USERNAME = (os.getenv("TELEGRAM_BOT_USERNAME") or "").strip().lstrip("@") or None
ADMIN_TELEGRAM_CHAT_ID = (os.getenv("ADMIN_TELEGRAM_CHAT_ID") or "").strip() or None

# 2. Email / Resend & SMTP Settings
RESEND_API_KEY = (os.getenv("RESEND_API_KEY") or "").strip() or None
SMTP_HOST = (os.getenv("SMTP_HOST") or "").strip() or None
SMTP_PORT = _get_int("SMTP_PORT", 587)
SMTP_USER = (os.getenv("SMTP_USER") or "").strip() or None
SMTP_PASSWORD = (os.getenv("SMTP_PASSWORD") or os.getenv("SMTP_PASS") or "").strip() or None
SMTP_FROM = (
    (os.getenv("SMTP_FROM") or os.getenv("FROM_EMAIL") or "").strip()
    or ("Look Out <alerts@trylookout.app>" if IS_PRODUCTION else SMTP_USER)
)
SMTP_TLS = _get_bool("SMTP_TLS", True)

# 3. CORS & Product Constraints
CORS_ORIGINS = [
    origin.strip()
    for origin in (os.getenv("CORS_ORIGINS") or "").split(",")
    if origin.strip()
]
MAX_ACTIVE_WATCHES_PER_USER = _get_int("MAX_ACTIVE_WATCHES_PER_USER", 2)

# 4. Timeouts & 25-Day Lifecycle Settings
GROQ_TIMEOUT_SECONDS = _get_float("GROQ_TIMEOUT_SECONDS", 15.0)
GROQ_GUARD_TIMEOUT_SECONDS = _get_float("GROQ_GUARD_TIMEOUT_SECONDS", 12.0)
STALE_CHECKIN_DAYS = _get_int("STALE_CHECKIN_DAYS", 25)
STALE_GRACE_HOURS = _get_int("STALE_GRACE_HOURS", 48)

# 5. Database Selection (strict production isolation)
RAW_DATABASE_URL = (os.getenv("DATABASE_URL") or "").strip() or None
TEST_DATABASE_URL = (os.getenv("TEST_DATABASE_URL") or "").strip() or None

if IS_PRODUCTION:
    # Never allow TEST_DATABASE_URL in production
    if TEST_DATABASE_URL:
        raise RuntimeError(
            "TEST_DATABASE_URL must not be set when APP_ENV=production."
        )
    if not RAW_DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is required when APP_ENV=production."
        )
    if "test" in RAW_DATABASE_URL.lower():
        raise RuntimeError(
            "Refusing to start in production with a database URL that looks like a test database."
        )
    DATABASE_URL = RAW_DATABASE_URL
    ACTIVE_DATABASE_URL = RAW_DATABASE_URL
else:
    DATABASE_URL = RAW_DATABASE_URL
    ACTIVE_DATABASE_URL = RAW_DATABASE_URL or TEST_DATABASE_URL

# 6. Model Constants
FAST_MODEL = "openai/gpt-oss-20b"   # Used for Source Discovery
SLOW_MODEL = "openai/gpt-oss-120b"  # Used for deep Diff Evaluation


def validate_production_config() -> None:
    """Call during FastAPI / bot startup to fail fast on missing production config."""
    if not IS_PRODUCTION:
        return

    missing = []
    if not AUTH_SECRET_KEY or AUTH_SECRET_KEY == "replace_with_a_long_random_secret_string" or len(AUTH_SECRET_KEY) < 32:
        missing.append("AUTH_SECRET_KEY (must be set and at least 32 chars)")
    if not DATABASE_URL:
        missing.append("DATABASE_URL")
    if not GROQ_API_KEY:
        missing.append("GROQ_API_KEY")
    if not TELEGRAM_BOT_TOKEN:
        missing.append("TELEGRAM_BOT_TOKEN")

    has_resend = bool(RESEND_API_KEY and SMTP_FROM)
    has_smtp = bool(SMTP_HOST and SMTP_PASSWORD and SMTP_FROM)
    if not (has_resend or has_smtp):
        if not SMTP_FROM:
            missing.append("SMTP_FROM")
        if not RESEND_API_KEY:
            if not SMTP_HOST:
                missing.append("SMTP_HOST")
            if not SMTP_PASSWORD:
                missing.append("SMTP_PASSWORD")

    if missing:
        raise RuntimeError(
            "Production configuration error—missing or invalid settings: "
            + ", ".join(missing)
        )
