import datetime
import hashlib
import os
import secrets
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import psycopg2
from psycopg2.extras import RealDictCursor

# Add the parent directory to the path so we can import config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

DEFAULT_OTP_TTL_MINUTES = 10
DEFAULT_OTP_MAX_ATTEMPTS = 5
DEFAULT_SESSION_TTL_DAYS = 30
DEFAULT_TELEGRAM_LINK_TTL_MINUTES = 15
DEFAULT_STALE_CHECKIN_DAYS = 25
DEFAULT_STALE_GRACE_HOURS = 48


def get_connection():
    """Establishes a connection to the PostgreSQL database with strict prod/test isolation."""
    if _is_production_env():
        test_url = (getattr(config, "TEST_DATABASE_URL", None) or os.getenv("TEST_DATABASE_URL") or "").strip()
        if test_url:
            raise RuntimeError("Refusing to connect in production while TEST_DATABASE_URL is set.")

        db_url = (
            getattr(config, "DATABASE_URL", None)
            or os.getenv("DATABASE_URL")
            or ""
        ).strip()
        if not db_url:
            raise RuntimeError("DATABASE_URL must be set when running in production.")
        if "test" in db_url.lower():
            raise RuntimeError("Refusing to connect in production with a test-like DATABASE_URL.")
    else:
        db_url = (
            (os.getenv("TEST_DATABASE_URL") or getattr(config, "TEST_DATABASE_URL", None) or "").strip()
            or (getattr(config, "DATABASE_URL", None) or os.getenv("DATABASE_URL") or "").strip()
        )
        if not db_url:
            raise ValueError("TEST_DATABASE_URL or DATABASE_URL is not set in config/environment!")

    return psycopg2.connect(db_url)


def _is_production_env() -> bool:
    if getattr(config, "IS_PRODUCTION", None) is not None:
        return bool(config.IS_PRODUCTION)
    env_name = (
        getattr(config, "APP_ENV", None)
        or os.getenv("APP_ENV")
        or os.getenv("ENVIRONMENT")
        or os.getenv("ENV")
        or "development"
    ).strip().lower()
    return env_name in ("production", "prod")


def _hash_secret(value: str) -> str:
    """Hashes OTPs, session tokens, and link tokens with SHA-256 + secret pepper before storage."""
    pepper = (
        getattr(config, "AUTH_SECRET_KEY", None)
        or os.getenv("AUTH_SECRET_KEY")
        or ""
    ).strip()

    if _is_production_env():
        if not pepper or pepper == "replace_with_a_long_random_secret_string" or len(pepper) < 32:
            raise RuntimeError("AUTH_SECRET_KEY must be set (32+ chars) in production.")
    elif not pepper:
        pepper = "lookout-local-dev-pepper"

    payload = f"{pepper}:{value}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _utc_now_naive() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _normalize_time_value(value, field_name: str = "time"):
    """Normalizes None, datetime.time, or HH:MM[:SS] string into a datetime.time or None."""
    if value is None:
        return None
    if isinstance(value, datetime.time):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        for fmt in ("%H:%M:%S", "%H:%M"):
            try:
                return datetime.datetime.strptime(cleaned, fmt).time()
            except ValueError:
                continue
        raise ValueError(f"Invalid {field_name} '{value}'. Expected HH:MM or HH:MM:SS.")
    raise ValueError(f"Invalid {field_name} type: {type(value).__name__}.")


def _normalize_timezone_value(tz_value: str | None) -> str | None:
    """Validates and normalizes an IANA timezone string or returns None."""
    if tz_value is None:
        return None
    cleaned = tz_value.strip()
    if not cleaned:
        return None

    aliases = {
        "IST": "Asia/Kolkata",
        "GMT": "UTC",
    }
    candidate = aliases.get(cleaned.upper(), cleaned)

    try:
        ZoneInfo(candidate)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Invalid timezone '{tz_value}'.") from exc
    return candidate


def init_db():
    """Creates the tables if they don't exist. Uses Postgres syntax."""
    print("Initializing PostgreSQL database...")
    conn = get_connection()
    try:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                telegram_id BIGINT UNIQUE,
                email TEXT,
                email_verified INTEGER DEFAULT 0,
                phone_number TEXT,
                phone_verified INTEGER DEFAULT 0,
                telegram_enabled INTEGER DEFAULT 1,
                email_enabled INTEGER DEFAULT 0,
                sms_enabled INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cursor.execute("""
            ALTER TABLE users ALTER COLUMN telegram_id DROP NOT NULL;
            ALTER TABLE users ADD COLUMN IF NOT EXISTS email TEXT;
            ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified INTEGER DEFAULT 0;
            ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_number TEXT;
            ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_verified INTEGER DEFAULT 0;
            ALTER TABLE users ADD COLUMN IF NOT EXISTS telegram_enabled INTEGER DEFAULT 1;
            ALTER TABLE users ADD COLUMN IF NOT EXISTS email_enabled INTEGER DEFAULT 0;
            ALTER TABLE users ADD COLUMN IF NOT EXISTS sms_enabled INTEGER DEFAULT 0;
        """)

        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_unique
            ON users (LOWER(email))
            WHERE email IS NOT NULL;
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS email_otps (
                id SERIAL PRIMARY KEY,
                email TEXT NOT NULL,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                code_hash TEXT NOT NULL,
                attempts INTEGER DEFAULT 0,
                max_attempts INTEGER DEFAULT 5,
                expires_at TIMESTAMP NOT NULL,
                used_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_email_otps_email
            ON email_otps (LOWER(email), created_at DESC);
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_sessions (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                token_hash TEXT UNIQUE NOT NULL,
                expires_at TIMESTAMP NOT NULL,
                revoked_at TIMESTAMP,
                last_used_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_user_sessions_user
            ON user_sessions (user_id);
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS telegram_link_tokens (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                token_hash TEXT UNIQUE NOT NULL,
                expires_at TIMESTAMP NOT NULL,
                used_at TIMESTAMP,
                linked_telegram_id BIGINT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS prompts (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES users(id),
                intent TEXT NOT NULL,
                target_url TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                active_window_start TIME,
                active_window_end TIME,
                source_timezone TEXT,
                next_scrape_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_scraped_at TIMESTAMP,
                last_checked_at TIMESTAMP,
                last_status TEXT,
                consecutive_failures INTEGER DEFAULT 0,
                protection_provider TEXT,
                protection_status_code INTEGER,
                last_confirmed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                checkin_sent_at TIMESTAMP,
                checkin_expires_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cursor.execute("""
            ALTER TABLE prompts ADD COLUMN IF NOT EXISTS last_scraped_at TIMESTAMP;
            ALTER TABLE prompts ADD COLUMN IF NOT EXISTS last_checked_at TIMESTAMP;
            ALTER TABLE prompts ADD COLUMN IF NOT EXISTS last_status TEXT;
            ALTER TABLE prompts ADD COLUMN IF NOT EXISTS protection_provider TEXT;
            ALTER TABLE prompts ADD COLUMN IF NOT EXISTS protection_status_code INTEGER;
            ALTER TABLE prompts ADD COLUMN IF NOT EXISTS last_confirmed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
            ALTER TABLE prompts ADD COLUMN IF NOT EXISTS checkin_sent_at TIMESTAMP;
            ALTER TABLE prompts ADD COLUMN IF NOT EXISTS checkin_expires_at TIMESTAMP;
        """)

        cursor.execute("""
            UPDATE prompts
            SET last_confirmed_at = COALESCE(last_confirmed_at, last_scraped_at, created_at, CURRENT_TIMESTAMP)
            WHERE last_confirmed_at IS NULL;
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS scrape_history (
                id SERIAL PRIMARY KEY,
                prompt_id INTEGER REFERENCES prompts(id) ON DELETE CASCADE,
                content_hash TEXT NOT NULL,
                sanitized_text TEXT NOT NULL,
                scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                prompt_id INTEGER REFERENCES prompts(id) ON DELETE SET NULL,
                channel TEXT NOT NULL,
                summary TEXT NOT NULL,
                delivered BOOLEAN NOT NULL DEFAULT FALSE,
                sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS issues (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES users(id),
                prompt_id INTEGER REFERENCES prompts(id) ON DELETE SET NULL,
                category TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT DEFAULT 'open',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        conn.commit()
        print("Database schema loaded successfully.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# --- PHASE 1: AUTH, EMAIL OTP, SESSION & TELEGRAM LINKING ---

def get_user_by_id(user_id: int):
    """Fetches user profile summary by internal ID."""
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT id, telegram_id, email, email_verified,
                   phone_number, phone_verified,
                   telegram_enabled, email_enabled, sms_enabled,
                   created_at
            FROM users
            WHERE id = %s
        """, (user_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_or_create_user_by_email(email: str) -> dict:
    """Finds an existing user by normalized email or creates a new email-authenticated user."""
    normalized = _normalize_email(email)
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT id, telegram_id, email, email_verified,
                   phone_number, phone_verified,
                   telegram_enabled, email_enabled, sms_enabled
            FROM users
            WHERE LOWER(email) = %s
        """, (normalized,))
        user = cursor.fetchone()

        if not user:
            cursor.execute("""
                INSERT INTO users (email, email_verified, telegram_enabled, email_enabled)
                VALUES (%s, 0, 0, 1)
                RETURNING id, telegram_id, email, email_verified,
                          phone_number, phone_verified,
                          telegram_enabled, email_enabled, sms_enabled
            """, (normalized,))
            user = cursor.fetchone()

        conn.commit()
        if not user:
            raise RuntimeError(f"Failed to load or create user for email '{normalized}'.")
        return dict(user)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def create_email_otp(email: str, ttl_minutes: int = DEFAULT_OTP_TTL_MINUTES) -> dict:
    """Generates a 6-digit OTP, invalidates prior unused OTPs for that email, and stores its hash."""
    normalized = _normalize_email(email)
    user = get_or_create_user_by_email(normalized)
    code = f"{secrets.randbelow(1_000_000):06d}"
    code_hash = _hash_secret(code)
    expires_at = _utc_now_naive() + datetime.timedelta(minutes=ttl_minutes)

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE email_otps
            SET used_at = CURRENT_TIMESTAMP
            WHERE LOWER(email) = %s AND used_at IS NULL
        """, (normalized,))

        cursor.execute("""
            INSERT INTO email_otps (email, user_id, code_hash, attempts, max_attempts, expires_at)
            VALUES (%s, %s, %s, 0, %s, %s)
        """, (normalized, user["id"], code_hash, DEFAULT_OTP_MAX_ATTEMPTS, expires_at))

        conn.commit()
        return {
            "code": code,
            "email": normalized,
            "user_id": user["id"],
            "expires_at": expires_at,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def verify_and_consume_email_otp(email: str, code: str) -> dict | None:
    """Verifies a 6-digit OTP atomically, marks it used once, and marks user email verified."""
    normalized = _normalize_email(email)
    clean_code = code.strip()
    now = _utc_now_naive()

    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT id, email, user_id, code_hash, attempts, max_attempts, expires_at, used_at
            FROM email_otps
            WHERE LOWER(email) = %s AND used_at IS NULL
            ORDER BY created_at DESC
            LIMIT 1
            FOR UPDATE
        """, (normalized,))
        otp_row = cursor.fetchone()

        if not otp_row:
            conn.rollback()
            return None

        if otp_row["expires_at"] <= now or otp_row["attempts"] >= otp_row["max_attempts"]:
            cursor.execute("""
                UPDATE email_otps
                SET used_at = CURRENT_TIMESTAMP
                WHERE id = %s AND used_at IS NULL
            """, (otp_row["id"],))
            conn.commit()
            return None

        expected_hash = _hash_secret(clean_code)
        if not secrets.compare_digest(expected_hash, otp_row["code_hash"]):
            next_attempts = otp_row["attempts"] + 1
            mark_used = next_attempts >= otp_row["max_attempts"]
            cursor.execute("""
                UPDATE email_otps
                SET attempts = %s,
                    used_at = CASE WHEN %s THEN CURRENT_TIMESTAMP ELSE used_at END
                WHERE id = %s AND used_at IS NULL
            """, (next_attempts, mark_used, otp_row["id"]))
            conn.commit()
            return None

        cursor.execute("""
            UPDATE email_otps
            SET used_at = CURRENT_TIMESTAMP,
                attempts = attempts + 1
            WHERE id = %s AND used_at IS NULL
            RETURNING id, user_id
        """, (otp_row["id"],))
        consumed = cursor.fetchone()
        if not consumed:
            conn.rollback()
            return None

        user_id = consumed["user_id"]
        if not user_id:
            cursor.execute("""
                SELECT id FROM users WHERE LOWER(email) = %s
            """, (normalized,))
            existing_user = cursor.fetchone()
            if existing_user:
                user_id = existing_user["id"]
            else:
                cursor.execute("""
                    INSERT INTO users (email, email_verified, telegram_enabled, email_enabled)
                    VALUES (%s, 1, 0, 1)
                    RETURNING id
                """, (normalized,))
                created_user = cursor.fetchone()
                user_id = created_user["id"]

        cursor.execute("""
            UPDATE users
            SET email = %s,
                email_verified = 1,
                email_enabled = 1
            WHERE id = %s
            RETURNING id, telegram_id, email, email_verified,
                      phone_number, phone_verified,
                      telegram_enabled, email_enabled, sms_enabled
        """, (normalized, user_id))
        user_row = cursor.fetchone()

        conn.commit()
        return dict(user_row) if user_row else None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def create_user_session(user_id: int, ttl_days: int = DEFAULT_SESSION_TTL_DAYS) -> dict:
    """Creates a new opaque session token and returns the raw token plus expiry."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_secret(raw_token)
    expires_at = _utc_now_naive() + datetime.timedelta(days=ttl_days)

    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            INSERT INTO user_sessions (user_id, token_hash, expires_at, last_used_at)
            VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
            RETURNING id, user_id, expires_at, created_at
        """, (user_id, token_hash, expires_at))
        session_row = cursor.fetchone()

        conn.commit()
        if not session_row:
            raise RuntimeError(f"Failed to create session for user_id={user_id}.")
        return {
            "token": raw_token,
            "session_id": session_row["id"],
            "user_id": session_row["user_id"],
            "expires_at": session_row["expires_at"],
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_user_by_session_token(raw_token: str) -> dict | None:
    """Validates a session token and returns the authenticated user record."""
    if not raw_token:
        return None
    token_hash = _hash_secret(raw_token.strip())
    now = _utc_now_naive()

    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT s.id AS session_id, s.expires_at,
                   u.id, u.telegram_id, u.email, u.email_verified,
                   u.phone_number, u.phone_verified,
                   u.telegram_enabled, u.email_enabled, u.sms_enabled
            FROM user_sessions s
            JOIN users u ON s.user_id = u.id
            WHERE s.token_hash = %s
              AND s.revoked_at IS NULL
              AND s.expires_at > %s
        """, (token_hash, now))
        row = cursor.fetchone()

        if not row:
            return None

        cursor.execute("""
            UPDATE user_sessions
            SET last_used_at = CURRENT_TIMESTAMP
            WHERE id = %s
        """, (row["session_id"],))

        conn.commit()
        return dict(row)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def revoke_user_session(raw_token: str) -> bool:
    """Revokes an active session token on logout."""
    if not raw_token:
        return False
    token_hash = _hash_secret(raw_token.strip())

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE user_sessions
            SET revoked_at = CURRENT_TIMESTAMP
            WHERE token_hash = %s AND revoked_at IS NULL
        """, (token_hash,))

        updated = cursor.rowcount > 0
        conn.commit()
        return updated
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def create_telegram_link_token(user_id: int, ttl_minutes: int = DEFAULT_TELEGRAM_LINK_TTL_MINUTES) -> dict:
    """Generates a single-use token (max 64 chars for Telegram /start payload) to link Telegram."""
    raw_token = secrets.token_urlsafe(24)
    token_hash = _hash_secret(raw_token)
    expires_at = _utc_now_naive() + datetime.timedelta(minutes=ttl_minutes)

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE telegram_link_tokens
            SET used_at = CURRENT_TIMESTAMP
            WHERE user_id = %s AND used_at IS NULL
        """, (user_id,))

        cursor.execute("""
            INSERT INTO telegram_link_tokens (user_id, token_hash, expires_at)
            VALUES (%s, %s, %s)
        """, (user_id, token_hash, expires_at))

        conn.commit()
        return {
            "token": raw_token,
            "expires_at": expires_at,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def consume_telegram_link_token(raw_token: str, telegram_id: int) -> dict:
    """
    Atomically consumes a /start <token> deep-link token and links telegram_id to the token's user_id.
    If telegram_id already belonged to a placeholder/bot-only user without email, reassigns its watches cleanly.
    """
    if not raw_token:
        return {"ok": False, "error": "Missing link token."}

    token_hash = _hash_secret(raw_token.strip())
    now = _utc_now_naive()

    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT id, user_id, expires_at, used_at
            FROM telegram_link_tokens
            WHERE token_hash = %s
            FOR UPDATE
        """, (token_hash,))
        link_row = cursor.fetchone()

        if not link_row:
            conn.rollback()
            return {"ok": False, "error": "Invalid Telegram link code."}

        if link_row["used_at"] is not None:
            conn.rollback()
            return {"ok": False, "error": "This Telegram link code has already been used."}

        if link_row["expires_at"] <= now:
            cursor.execute("""
                UPDATE telegram_link_tokens
                SET used_at = CURRENT_TIMESTAMP
                WHERE id = %s AND used_at IS NULL
            """, (link_row["id"],))
            conn.commit()
            return {"ok": False, "error": "This Telegram link code has expired. Generate a new one on the web app."}

        target_user_id = link_row["user_id"]

        cursor.execute("""
            SELECT id, email
            FROM users
            WHERE telegram_id = %s AND id <> %s
            FOR UPDATE
        """, (telegram_id, target_user_id))
        existing_tg_user = cursor.fetchone()

        if existing_tg_user:
            if existing_tg_user["email"]:
                conn.rollback()
                return {"ok": False, "error": "This Telegram account is already linked to another Look Out account."}

            old_user_id = existing_tg_user["id"]
            cursor.execute("UPDATE prompts SET user_id = %s WHERE user_id = %s", (target_user_id, old_user_id))
            cursor.execute("UPDATE alerts SET user_id = %s WHERE user_id = %s", (target_user_id, old_user_id))
            cursor.execute("UPDATE issues SET user_id = %s WHERE user_id = %s", (target_user_id, old_user_id))
            cursor.execute("UPDATE users SET telegram_id = NULL, telegram_enabled = 0 WHERE id = %s", (old_user_id,))

        cursor.execute("""
            UPDATE telegram_link_tokens
            SET used_at = CURRENT_TIMESTAMP,
                linked_telegram_id = %s
            WHERE id = %s AND used_at IS NULL
            RETURNING id
        """, (telegram_id, link_row["id"]))
        consumed = cursor.fetchone()
        if not consumed:
            conn.rollback()
            return {"ok": False, "error": "This Telegram link code has already been used."}

        cursor.execute("""
            UPDATE users
            SET telegram_id = %s,
                telegram_enabled = 1
            WHERE id = %s
            RETURNING id, telegram_id, email, email_verified, telegram_enabled, email_enabled
        """, (telegram_id, target_user_id))
        updated_user = cursor.fetchone()

        conn.commit()
        if not updated_user:
            return {"ok": False, "error": "Target user account not found."}
        return {"ok": True, "user": dict(updated_user)}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# --- NEW MIN-HEAP SCHEDULER FUNCTIONS ---

def get_next_scrape_deadline():
    """Fetches the absolute soonest timestamp required for the next active scrape."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT MIN(next_scrape_at)
            FROM prompts
            WHERE is_active = 1
        """)
        result = cursor.fetchone()
        return result[0] if result else None
    finally:
        conn.close()


def get_next_wake_deadline():
    """Earliest deadline across active watches and due 12h cooldown probes."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT MIN(next_scrape_at)
            FROM prompts
            WHERE (is_active = 1)
               OR (is_active = 0 AND last_status = 'cooldown_12h')
        """)
        row = cursor.fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def get_due_prompts():
    """Fetches ONLY active watches whose scheduled time has passed."""
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT prompts.id, prompts.user_id, prompts.target_url, prompts.intent, users.telegram_id,
                   prompts.active_window_start, prompts.active_window_end, prompts.source_timezone,
                   prompts.protection_provider, prompts.protection_status_code, prompts.last_status,
                   prompts.consecutive_failures
            FROM prompts
            JOIN users ON prompts.user_id = users.id
            WHERE prompts.is_active = 1 AND prompts.next_scrape_at <= CURRENT_TIMESTAMP
        """)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_due_cooldown_prompts() -> list[dict]:
    """Fetches watches in 12h cooldown whose recovery probe is due."""
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT p.id, p.user_id, p.target_url, p.intent, u.telegram_id,
                   p.active_window_start, p.active_window_end, p.source_timezone,
                   p.protection_provider, p.protection_status_code, p.last_status
            FROM prompts p
            JOIN users u ON p.user_id = u.id
            WHERE p.is_active = 0
              AND p.last_status = 'cooldown_12h'
              AND p.next_scrape_at <= CURRENT_TIMESTAMP
        """)
        return [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()


def set_watch_cooldown_12h(prompt_id: int, user_id: int, cooldown_hours: int = 12, status: str = "cooldown_12h"):
    """Pauses a watch for cooldown_hours without touching 25-day check-in timestamps."""
    resume_at = _utc_now_naive() + datetime.timedelta(hours=cooldown_hours)
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE prompts
            SET is_active = 0,
                last_status = %s,
                last_checked_at = CURRENT_TIMESTAMP,
                next_scrape_at = %s
            WHERE id = %s AND user_id = %s
        """, (status, resume_at, prompt_id, user_id))
        conn.commit()
        return resume_at
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def quietly_resume_watch(prompt_id: int, user_id: int):
    """Resumes a watch after a successful post-12h probe without sending an email."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE prompts
            SET is_active = 1,
                consecutive_failures = 0,
                last_status = 'recovered',
                last_checked_at = CURRENT_TIMESTAMP,
                next_scrape_at = CURRENT_TIMESTAMP
            WHERE id = %s AND user_id = %s
        """, (prompt_id, user_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def mark_permanently_blocked(prompt_id: int, user_id: int):
    """Pauses a watch permanently after the post-12h probe still fails."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE prompts
            SET is_active = 0,
                last_status = 'auto_paused_blocked',
                last_checked_at = CURRENT_TIMESTAMP
            WHERE id = %s AND user_id = %s
        """, (prompt_id, user_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def record_watch_check(prompt_id: int, status: str, scraped: bool = False):
    """Records every scan attempt (including unchanged or failed) with timestamp and status."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        if scraped:
            cursor.execute("""
                UPDATE prompts
                SET last_checked_at = CURRENT_TIMESTAMP,
                    last_scraped_at = CURRENT_TIMESTAMP,
                    last_status = %s
                WHERE id = %s
            """, (status, prompt_id))
        else:
            cursor.execute("""
                UPDATE prompts
                SET last_checked_at = CURRENT_TIMESTAMP,
                    last_status = %s
                WHERE id = %s
            """, (status, prompt_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_next_scrape_time(prompt_id: int, next_scrape_at, status: str = "checked"):
    """Pushes the deadline forward after a scan attempt and records check metadata accurately."""
    scraped_ok = status in ("baseline_saved", "noise_saved", "triggered_paused")
    conn = get_connection()
    try:
        cursor = conn.cursor()
        if scraped_ok:
            cursor.execute("""
                UPDATE prompts
                SET next_scrape_at = %s,
                    last_scraped_at = CURRENT_TIMESTAMP,
                    last_checked_at = CURRENT_TIMESTAMP,
                    last_status = %s
                WHERE id = %s
            """, (next_scrape_at, status, prompt_id))
        else:
            cursor.execute("""
                UPDATE prompts
                SET next_scrape_at = %s,
                    last_checked_at = CURRENT_TIMESTAMP,
                    last_status = %s
                WHERE id = %s
            """, (next_scrape_at, status, prompt_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_watch_protection(prompt_id: int, provider: str | None, status_code: int | None):
    """Persists passive WAF/bot protection metadata for a watch."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE prompts
            SET protection_provider = %s,
                protection_status_code = %s
            WHERE id = %s
        """, (provider, status_code, prompt_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def trigger_watch_now(user_id: int, prompt_id: int) -> bool:
    """Marks a watch due immediately for manual trigger ('Scan Now')."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE prompts
            SET next_scrape_at = CURRENT_TIMESTAMP
            WHERE id = %s AND user_id = %s
        """, (prompt_id, user_id))
        rows_affected = cursor.rowcount
        conn.commit()
        return rows_affected > 0
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_watch_schedule(user_id: int, prompt_id: int, active_window_start=None,
                          active_window_end=None, source_timezone=None,
                          next_scrape_at=None) -> bool:
    """Updates time window, timezone, or next scheduled time for a watch."""
    norm_start = _normalize_time_value(active_window_start, "active_window_start")
    norm_end = _normalize_time_value(active_window_end, "active_window_end")
    norm_tz = _normalize_timezone_value(source_timezone)

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE prompts
            SET active_window_start = %s,
                active_window_end = %s,
                source_timezone = %s,
                next_scrape_at = COALESCE(%s, next_scrape_at)
            WHERE id = %s AND user_id = %s
        """, (norm_start, norm_end, norm_tz, next_scrape_at, prompt_id, user_id))
        rows_affected = cursor.rowcount
        conn.commit()
        return rows_affected > 0
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def add_new_watch(user_id: int, intent: str, target_url: str,
                  active_window_start=None, active_window_end=None,
                  source_timezone=None,
                  protection_provider: str | None = None,
                  protection_status_code: int | None = None):
    """Atomically checks active watch capacity and inserts a new active watch."""
    norm_start = _normalize_time_value(active_window_start, "active_window_start")
    norm_end = _normalize_time_value(active_window_end, "active_window_end")
    norm_tz = _normalize_timezone_value(source_timezone)
    max_active = int(getattr(config, "MAX_ACTIVE_WATCHES_PER_USER", 2))

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE id = %s FOR UPDATE", (user_id,))
        if not cursor.fetchone():
            raise ValueError(f"User {user_id} does not exist.")

        cursor.execute("""
            SELECT COUNT(*)
            FROM prompts
            WHERE user_id = %s AND is_active = 1
        """, (user_id,))
        active_count = cursor.fetchone()[0]
        if active_count >= max_active:
            raise ValueError(
                f"Active watch limit reached ({max_active}/{max_active}). Pause or delete an active watch first."
            )

        cursor.execute("""
            INSERT INTO prompts (user_id, intent, target_url, is_active,
                                 active_window_start, active_window_end, source_timezone,
                                 next_scrape_at, consecutive_failures,
                                 protection_provider, protection_status_code,
                                 last_confirmed_at)
            VALUES (%s, %s, %s, 1, %s, %s, %s, CURRENT_TIMESTAMP, 0, %s, %s, CURRENT_TIMESTAMP)
            RETURNING id
        """, (
            user_id, intent, target_url, norm_start, norm_end, norm_tz,
            protection_provider, protection_status_code
        ))
        row = cursor.fetchone()
        conn.commit()
        if not row:
            raise RuntimeError("Failed to insert new watch.")
        return row[0]
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# --- 25-DAY "STILL WATCHING?" LIFECYCLE FUNCTIONS ---

def get_stale_checkin_candidates(
    checkin_days: int | None = None,
    stale_days: int = DEFAULT_STALE_CHECKIN_DAYS,
):
    """Fetches active watches that have not been confirmed within checkin_days and have no pending check-in."""
    effective_days = checkin_days if checkin_days is not None else stale_days
    cutoff = _utc_now_naive() - datetime.timedelta(days=effective_days)
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT p.id, p.user_id, p.intent, p.target_url,
                   p.last_confirmed_at, p.checkin_sent_at, p.checkin_expires_at,
                   u.email, u.email_enabled, u.telegram_id, u.telegram_enabled
            FROM prompts p
            JOIN users u ON p.user_id = u.id
            WHERE p.is_active = 1
              AND p.checkin_sent_at IS NULL
              AND COALESCE(p.last_confirmed_at, p.created_at) <= %s
        """, (cutoff,))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def mark_checkin_sent(prompt_id: int, grace_hours: int = DEFAULT_STALE_GRACE_HOURS):
    """Marks a 25-day check-in prompt as sent and sets its 48-hour grace expiry."""
    now = _utc_now_naive()
    expires_at = now + datetime.timedelta(hours=grace_hours)
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            UPDATE prompts
            SET checkin_sent_at = %s,
                checkin_expires_at = %s
            WHERE id = %s
            RETURNING id, checkin_sent_at, checkin_expires_at
        """, (now, expires_at, prompt_id))
        row = cursor.fetchone()
        conn.commit()
        return dict(row) if row else None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_expired_checkin_prompts():
    """Fetches active watches whose 48-hour check-in grace window has expired without confirmation."""
    now = _utc_now_naive()
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT p.id, p.user_id, p.intent, p.target_url,
                   p.checkin_sent_at, p.checkin_expires_at,
                   u.email, u.email_enabled, u.telegram_id, u.telegram_enabled
            FROM prompts p
            JOIN users u ON p.user_id = u.id
            WHERE p.is_active = 1
              AND p.checkin_sent_at IS NOT NULL
              AND p.checkin_expires_at IS NOT NULL
              AND p.checkin_expires_at <= %s
        """, (now,))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def confirm_watch_active(user_id: int, prompt_id: int) -> bool:
    """Confirms the user is still watching, clears pending check-in timestamps, and resets failures."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE prompts
            SET is_active = 1,
                last_confirmed_at = CURRENT_TIMESTAMP,
                checkin_sent_at = NULL,
                checkin_expires_at = NULL,
                consecutive_failures = 0,
                next_scrape_at = CURRENT_TIMESTAMP
            WHERE id = %s AND user_id = %s
        """, (prompt_id, user_id))
        rows_affected = cursor.rowcount
        conn.commit()
        return rows_affected > 0
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def auto_pause_stale_watch(prompt_id: int, status: str = "auto_paused_stale") -> bool:
    """Auto-pauses an unanswered stale watch after the grace window expires."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE prompts
            SET is_active = 0,
                last_status = %s,
                checkin_sent_at = NULL,
                checkin_expires_at = NULL
            WHERE id = %s AND is_active = 1
        """, (status, prompt_id))
        rows_affected = cursor.rowcount
        conn.commit()
        return rows_affected > 0
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def auto_pause_expired_checkins(status: str = "auto_paused_stale") -> list[dict]:
    """Auto-pauses all expired check-in watches and returns the rows that were paused."""
    expired_rows = get_expired_checkin_prompts()
    paused = []
    for watch in expired_rows:
        if auto_pause_stale_watch(watch["id"], status=status):
            paused.append(watch)
    return paused


# --- CIRCUIT BREAKER FUNCTIONS (L-07 & L-14) ---

def increment_failure(prompt_id: int) -> int:
    """Increments the failure count atomically and returns the new count."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE prompts
            SET consecutive_failures = consecutive_failures + 1,
                last_checked_at = CURRENT_TIMESTAMP,
                last_status = 'error'
            WHERE id = %s
            RETURNING consecutive_failures
        """, (prompt_id,))
        row = cursor.fetchone()
        conn.commit()
        return row[0] if row else 0
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def reset_failure(prompt_id: int):
    """Resets the failure counter to 0 on a successful scrape."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE prompts SET consecutive_failures = 0 WHERE id = %s", (prompt_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_latest_hash(prompt_id: int) -> str:
    """Gets the most recent SHA-256 hash for a specific prompt."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT content_hash FROM scrape_history
            WHERE prompt_id = %s
            ORDER BY scraped_at DESC LIMIT 1
        """, (prompt_id,))
        result = cursor.fetchone()
        return result[0] if result else None
    finally:
        conn.close()


def save_scrape_history(prompt_id: int, content_hash: str, sanitized_text: str):
    """Saves a new scrape event to the memory bank."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO scrape_history (prompt_id, content_hash, sanitized_text)
            VALUES (%s, %s, %s)
        """, (prompt_id, content_hash, sanitized_text))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_watch_history(user_id: int, prompt_id: int, limit: int = 20):
    """Fetches scan history entries for a specific watch owned by user_id."""
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT sh.id, sh.prompt_id, sh.content_hash, sh.sanitized_text, sh.scraped_at
            FROM scrape_history sh
            JOIN prompts p ON sh.prompt_id = p.id
            WHERE p.id = %s AND p.user_id = %s
            ORDER BY sh.scraped_at DESC
            LIMIT %s
        """, (prompt_id, user_id, limit))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def create_alert(user_id: int, prompt_id: int, channel: str, summary: str, delivered: bool):
    """Records a dispatched alert attempt for the triggers/alerts feed."""
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            INSERT INTO alerts (user_id, prompt_id, channel, summary, delivered)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id, user_id, prompt_id, channel, summary, delivered, sent_at
        """, (user_id, prompt_id, channel, summary, delivered))
        row = cursor.fetchone()
        conn.commit()
        if not row:
            raise RuntimeError("Failed to insert alert record.")
        return dict(row)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_user_alerts(user_id: int, limit: int = 50):
    """Fetches recent alerts for a user."""
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT a.id, a.user_id, a.prompt_id, a.channel, a.summary, a.delivered, a.sent_at,
                   p.target_url, p.intent
            FROM alerts a
            LEFT JOIN prompts p ON a.prompt_id = p.id
            WHERE a.user_id = %s
            ORDER BY a.sent_at DESC
            LIMIT %s
        """, (user_id, limit))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def check_user_limit(user_id: int) -> bool:
    """Checks if a user has reached their maximum allowed active watches."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM prompts WHERE user_id = %s AND is_active = 1", (user_id,))
        row = cursor.fetchone()
        active_count = row[0] if row else 0
        return active_count < config.MAX_ACTIVE_WATCHES_PER_USER
    finally:
        conn.close()


def get_or_create_user(telegram_id: int) -> int:
    """Ensures the user exists in our database and returns their internal ID."""
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT id FROM users WHERE telegram_id = %s", (telegram_id,))
        user = cursor.fetchone()

        if user:
            user_id = user["id"]
        else:
            cursor.execute(
                "INSERT INTO users (telegram_id) VALUES (%s) RETURNING id",
                (telegram_id,)
            )
            created = cursor.fetchone()
            if not created:
                raise RuntimeError(f"Failed to create user for telegram_id={telegram_id}.")
            user_id = created["id"]

        conn.commit()
        return user_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def pause_all_user_watches(user_id: int):
    """Sets is_active to 0 for all of a user's watches."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE prompts SET is_active = 0 WHERE user_id = %s", (user_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def pause_prompt(user_id: int, prompt_id: int) -> bool:
    """Pauses a single watch owned by user_id."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE prompts SET is_active = 0
            WHERE id = %s AND user_id = %s
        """, (prompt_id, user_id))
        rows_affected = cursor.rowcount
        conn.commit()
        return rows_affected > 0
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_user_prompts(user_id: int):
    """Fetches all prompts (active and paused) with timing, check status, protection, and baseline info."""
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT p.id, p.intent, p.target_url, p.is_active,
                   p.active_window_start, p.active_window_end, p.source_timezone,
                   p.next_scrape_at, p.last_scraped_at, p.last_checked_at, p.last_status,
                   p.consecutive_failures, p.protection_provider, p.protection_status_code,
                   p.last_confirmed_at, p.checkin_sent_at, p.checkin_expires_at,
                   p.created_at,
                   (
                       SELECT sh.sanitized_text
                       FROM scrape_history sh
                       WHERE sh.prompt_id = p.id
                       ORDER BY sh.scraped_at ASC
                       LIMIT 1
                   ) AS initial_baseline_text,
                   (
                       SELECT sh.sanitized_text
                       FROM scrape_history sh
                       WHERE sh.prompt_id = p.id
                       ORDER BY sh.scraped_at DESC
                       LIMIT 1
                   ) AS latest_text,
                   (
                       SELECT COUNT(*)
                       FROM scrape_history sh
                       WHERE sh.prompt_id = p.id
                   ) AS history_count
            FROM prompts p
            WHERE p.user_id = %s
            ORDER BY p.id ASC
        """, (user_id,))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def resume_prompt(user_id: int, prompt_id: int) -> bool:
    """Sets a specific watch to active, clears cooldown/block status, and resets check-ins."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE prompts
            SET is_active = 1,
                last_status = 'manual_resumed',
                consecutive_failures = 0,
                last_confirmed_at = CURRENT_TIMESTAMP,
                checkin_sent_at = NULL,
                checkin_expires_at = NULL,
                next_scrape_at = CURRENT_TIMESTAMP
            WHERE id = %s AND user_id = %s
        """, (prompt_id, user_id))
        rows_affected = cursor.rowcount
        conn.commit()
        return rows_affected > 0
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_watch(user_id: int, prompt_id: int) -> bool:
    """Permanently deletes a single watch and its scrape history for user_id."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            DELETE FROM scrape_history
            WHERE prompt_id IN (
                SELECT id FROM prompts WHERE id = %s AND user_id = %s
            )
        """, (prompt_id, user_id))

        cursor.execute("""
            DELETE FROM prompts
            WHERE id = %s AND user_id = %s
        """, (prompt_id, user_id))

        rows_affected = cursor.rowcount
        conn.commit()
        return rows_affected > 0
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_all_user_watches(user_id: int):
    """Permanently deletes all of a user's watches."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            DELETE FROM scrape_history
            WHERE prompt_id IN (SELECT id FROM prompts WHERE user_id = %s)
        """, (user_id,))

        cursor.execute("DELETE FROM prompts WHERE user_id = %s", (user_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_previous_text(prompt_id: int):
    """Fetches the last sanitized text to send to Groq for diffing."""
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT sanitized_text FROM scrape_history
            WHERE prompt_id = %s
            ORDER BY scraped_at DESC LIMIT 1
        """, (prompt_id,))
        row = cursor.fetchone()
        return row["sanitized_text"] if row else ""
    finally:
        conn.close()


# --- OPT-IN ALERT CHANNELS & ISSUE BOX FUNCTIONS ---

def get_user_notification_settings(user_id: int):
    """Fetches opt-in alert settings and contact info for Telegram and Gmail."""
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT id, telegram_id,
                   email, email_verified,
                   telegram_enabled, email_enabled
            FROM users
            WHERE id = %s
        """, (user_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_user_notification_settings(user_id: int,
                                      telegram_enabled: bool = None,
                                      email: str = None,
                                      email_verified: bool = None,
                                      email_enabled: bool = None):
    """Updates user-selected opt-in channels and resets stale email verification when email changes."""
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT email
            FROM users
            WHERE id = %s
            FOR UPDATE
        """, (user_id,))
        current = cursor.fetchone()
        if not current:
            conn.rollback()
            return None

        norm_email = _normalize_email(email) if email else None
        email_changed = norm_email is not None and norm_email != (current["email"] or "").lower()

        effective_email_verified = (
            0 if email_changed else (int(email_verified) if email_verified is not None else None)
        )

        cursor.execute("""
            UPDATE users
            SET telegram_enabled = COALESCE(%s, telegram_enabled),
                email = COALESCE(%s, email),
                email_verified = COALESCE(%s, email_verified),
                email_enabled = COALESCE(%s, email_enabled)
            WHERE id = %s
            RETURNING id, telegram_id, email, email_verified,
                      telegram_enabled, email_enabled
        """, (
            int(telegram_enabled) if telegram_enabled is not None else None,
            norm_email,
            effective_email_verified,
            int(email_enabled) if email_enabled is not None else None,
            user_id,
        ))
        updated = cursor.fetchone()
        conn.commit()
        return dict(updated) if updated else None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def create_issue_report(user_id: int, category: str, message: str, prompt_id: int = None):
    """Saves a user-submitted issue report from the control panel Issue Box."""
    conn = get_connection()
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            INSERT INTO issues (user_id, prompt_id, category, message, status)
            VALUES (%s, %s, %s, %s, 'open')
            RETURNING id, user_id, prompt_id, category, message, status, created_at
        """, (user_id, prompt_id, category, message))
        issue = cursor.fetchone()
        conn.commit()
        if not issue:
            raise RuntimeError("Failed to insert issue report.")
        return dict(issue)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
