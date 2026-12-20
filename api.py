"""
Look Out - FastAPI Backend Layer
Exposes authentication, watch intake/management, opt-in alert channels, and issue reporting for the web UI.
"""
import asyncio
import datetime
import json
import os
import re
import smtplib
import sys
import time
import urllib.error
import urllib.request
from email.message import EmailMessage
from typing import Optional

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field

# Ensure project root modules are importable
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.append(ROOT_DIR)

import config
from database.manager import (
    DEFAULT_SESSION_TTL_DAYS,
    add_new_watch,
    check_user_limit,
    confirm_watch_active,
    create_email_otp,
    create_issue_report,
    create_telegram_link_token,
    create_user_session,
    delete_watch,
    get_user_alerts,
    get_user_by_session_token,
    get_user_notification_settings,
    get_user_prompts,
    get_watch_history,
    init_db,
    pause_prompt,
    resume_prompt,
    revoke_user_session,
    trigger_watch_now,
    update_user_notification_settings,
    update_watch_schedule,
    verify_and_consume_email_otp,
)
from intelligence.evaluator import extract_watch_parameters, has_schedule_cues, infer_default_schedule
from intelligence.guard import validate_and_format_intent
from utils.url_check import check_url_with_protection

try:
    from Bot import notify_admin_issue as _bot_notify_admin_issue
except Exception as exc:
    print(f"Warning: Could not import notify_admin_issue from Bot: {exc}")
    _bot_notify_admin_issue = None

DEFAULT_PROTECTION_MESSAGE = (
    "This site blocks bots and our dev is broke (₹0 proxy budget) — "
    "we'll try, may fail sometimes."
)


def _build_protection_warning(protection: Optional[dict]) -> Optional[dict]:
    if not protection or not protection.get("protected"):
        return None
    return {
        "protected": True,
        "provider": protection.get("provider") or "WAF / Challenge",
        "status_code": protection.get("status_code"),
        "reason": protection.get("reason"),
        "message": protection.get("message") or DEFAULT_PROTECTION_MESSAGE,
    }


def _dispatch_admin_issue_alert(issue: dict, reporter_user: dict):
    """Sends an instant Telegram ping to ADMIN_TELEGRAM_CHAT_ID if configured, never failing the API response."""
    admin_chat_id = (
        getattr(config, "ADMIN_TELEGRAM_CHAT_ID", None)
        or os.getenv("ADMIN_TELEGRAM_CHAT_ID")
        or ""
    ).strip()
    bot_token = (
        getattr(config, "TELEGRAM_BOT_TOKEN", None)
        or os.getenv("TELEGRAM_BOT_TOKEN")
        or ""
    ).strip()

    if _bot_notify_admin_issue is not None:
        try:
            _bot_notify_admin_issue(issue, reporter_user.get("telegram_id"))
            return
        except TypeError:
            try:
                _bot_notify_admin_issue(issue)
                return
            except Exception as exc:
                print(f"Admin issue notification via Bot failed: {exc}")
        except Exception as exc:
            print(f"Admin issue notification via Bot failed: {exc}")

    if admin_chat_id and bot_token:
        text = (
            f"🚨 *New Look Out Issue Report*\n"
            f"*ID:* `{issue.get('id')}` | *Category:* `{issue.get('category')}`\n"
            f"*User ID:* `{reporter_user.get('id')}` | *Email:* `{reporter_user.get('email') or 'N/A'}`\n"
            f"*Watch ID:* `{issue.get('prompt_id') or 'N/A'}`\n"
            f"*Message:* {issue.get('message')}"
        )
        try:
            payload = json.dumps({
                "chat_id": admin_chat_id,
                "text": text,
                "parse_mode": "Markdown",
            }).encode("utf-8")
            req = urllib.request.Request(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8):
                pass
        except Exception as exc:
            print(f"Fallback Telegram admin alert failed: {exc}")


WAKE_FLAG_PATH = os.path.join(ROOT_DIR, "wake_daemon.flag")
SESSION_COOKIE_NAME = "lookout_session"

app = FastAPI(title="Look Out API", version="1.0.0")

FRONTEND_ORIGINS = (
    getattr(config, "CORS_ORIGINS", None)
    or [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RequestOtpRequest(BaseModel):
    email: EmailStr


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=4, max_length=12)


class ChatIntakeRequest(BaseModel):
    message: str = Field(..., min_length=1)
    url: Optional[str] = None


class CreateWatchRequest(BaseModel):
    intent: str = Field(..., min_length=1)
    target_url: str = Field(..., min_length=1)
    active_window_start: Optional[str] = None
    active_window_end: Optional[str] = None
    source_timezone: Optional[str] = None


class ScheduleUpdateRequest(BaseModel):
    active_window_start: Optional[str] = None
    active_window_end: Optional[str] = None
    source_timezone: Optional[str] = None
    next_scrape_at: Optional[str] = None


class NotificationSettingsRequest(BaseModel):
    telegram_enabled: Optional[bool] = None
    email: Optional[str] = None
    email_verified: Optional[bool] = None
    email_enabled: Optional[bool] = None


class IssueCreateRequest(BaseModel):
    category: str = Field(default="general", min_length=1)
    message: str = Field(..., min_length=1)
    prompt_id: Optional[int] = None


def trigger_daemon_wake():
    """Creates wake_daemon.flag so main.py wakes from sleep immediately."""
    try:
        with open(WAKE_FLAG_PATH, "w", encoding="utf-8"):
            pass
    except OSError as exc:
        print(f"Failed to create wake flag: {exc}")


def _iso_or_none(value) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        iso = value.isoformat()
        return iso if iso.endswith("Z") or "+" in iso else f"{iso}Z"
    if isinstance(value, datetime.time):
        return value.isoformat()
    return str(value)


def _shape_watch(watch: dict) -> dict:
    """Shapes a watch row with explicit status, locked baseline, schedule, timing, and check-in fields."""
    is_active = watch.get("is_active") == 1
    locked_baseline = watch.get("initial_baseline_text")
    latest_text = watch.get("latest_text")
    history_count = int(watch.get("history_count") or 0)
    failures = int(watch.get("consecutive_failures") or 0)

    provider = watch.get("protection_provider")
    protection_warning = (
        {
            "protected": True,
            "provider": provider,
            "status_code": watch.get("protection_status_code"),
            "reason": "persisted_provider",
            "message": DEFAULT_PROTECTION_MESSAGE,
        }
        if provider
        else None
    )

    checkin_sent_at = watch.get("checkin_sent_at")
    checkin_expires_at = watch.get("checkin_expires_at")
    checkin_pending = bool(is_active and checkin_sent_at is not None)
    last_status = watch.get("last_status")

    if is_active:
        status_label = "active"
    elif last_status == "cooldown_12h":
        status_label = "cooldown_12h"
    elif last_status == "auto_paused_blocked":
        status_label = "blocked"
    elif last_status == "auto_paused_stale":
        status_label = "stale_paused"
    else:
        status_label = "paused"

    in_cooldown_12h = (not is_active) and last_status == "cooldown_12h"
    auto_paused_blocked = (not is_active) and last_status == "auto_paused_blocked"

    shaped = dict(watch)
    shaped.update({
        "watch_id": watch.get("id"),
        "status": status_label,
        "is_active": 1 if is_active else 0,
        "is_paused": not is_active,
        "has_locked_baseline": bool(locked_baseline),
        "locked_baseline_text": locked_baseline,
        "latest_snapshot_text": latest_text,
        "snapshot_count": history_count,
        "protection_warning": protection_warning,
        "checkin_pending": checkin_pending,
        "last_confirmed_at": _iso_or_none(watch.get("last_confirmed_at")),
        "checkin_sent_at": _iso_or_none(checkin_sent_at),
        "checkin_expires_at": _iso_or_none(checkin_expires_at),
        "active_window_start": _iso_or_none(watch.get("active_window_start")),
        "active_window_end": _iso_or_none(watch.get("active_window_end")),
        "next_scrape_at": _iso_or_none(watch.get("next_scrape_at")),
        "last_scraped_at": _iso_or_none(watch.get("last_scraped_at")),
        "last_checked_at": _iso_or_none(watch.get("last_checked_at")),
        "created_at": _iso_or_none(watch.get("created_at")),
        "schedule": {
            "active_window_start": _iso_or_none(watch.get("active_window_start")),
            "active_window_end": _iso_or_none(watch.get("active_window_end")),
            "source_timezone": watch.get("source_timezone"),
        },
        "timing": {
            "next_scrape_at": _iso_or_none(watch.get("next_scrape_at")),
            "last_scraped_at": _iso_or_none(watch.get("last_scraped_at")),
            "last_checked_at": _iso_or_none(watch.get("last_checked_at")),
            "last_confirmed_at": _iso_or_none(watch.get("last_confirmed_at")),
            "checkin_sent_at": _iso_or_none(checkin_sent_at),
            "checkin_expires_at": _iso_or_none(checkin_expires_at),
        },
        "baseline": {
            "has_locked_baseline": bool(locked_baseline),
            "locked_baseline_text": locked_baseline,
            "latest_snapshot_text": latest_text,
            "snapshot_count": history_count,
        },
        "health": {
            "last_status": last_status,
            "consecutive_failures": failures,
            "circuit_breaker_tripped": (not is_active) and failures >= 3,
            "cooldown_12h": in_cooldown_12h,
            "auto_paused_blocked": auto_paused_blocked,
            "checkin_pending": checkin_pending,
            "auto_paused_stale": (not is_active) and last_status == "auto_paused_stale",
        },
    })
    return shaped


def _shape_history_entry(entry: dict) -> dict:
    """Shapes a scrape_history row for clean UI timeline rendering."""
    text = entry.get("sanitized_text") or ""
    single_line = " ".join(text.split())
    content_hash = entry.get("content_hash") or ""
    shaped = dict(entry)
    shaped.update({
        "history_id": entry.get("id"),
        "watch_id": entry.get("prompt_id"),
        "short_hash": content_hash[:10] if content_hash else None,
        "preview": single_line[:180] + ("..." if len(single_line) > 180 else ""),
        "char_count": len(text),
        "scraped_at": _iso_or_none(entry.get("scraped_at")),
    })
    return shaped


def _shape_alert_entry(alert: dict) -> dict:
    """Shapes an alert row for clean UI feed rendering."""
    delivered = bool(alert.get("delivered"))
    shaped = dict(alert)
    shaped.update({
        "alert_id": alert.get("id"),
        "watch_id": alert.get("prompt_id"),
        "delivered": delivered,
        "delivery_status": "delivered" if delivered else "failed",
        "sent_at": _iso_or_none(alert.get("sent_at")),
    })
    return shaped


def _shape_notification_settings(settings: dict) -> dict:
    """Shapes user notification settings with explicit channel readiness flags."""
    telegram_linked = settings.get("telegram_id") is not None
    telegram_enabled = bool(settings.get("telegram_enabled"))
    email = settings.get("email")
    email_verified = bool(settings.get("email_verified"))
    email_enabled = bool(settings.get("email_enabled"))

    shaped = dict(settings)
    shaped.update({
        "telegram_linked": telegram_linked,
        "telegram_enabled": telegram_enabled,
        "email_verified": email_verified,
        "email_enabled": email_enabled,
        "channels": {
            "telegram": {
                "enabled": telegram_enabled,
                "linked": telegram_linked,
                "ready": telegram_linked and telegram_enabled,
                "telegram_id": settings.get("telegram_id"),
            },
            "email": {
                "enabled": email_enabled,
                "verified": email_verified,
                "ready": bool(email) and email_enabled,
                "address": email,
            },
        },
    })
    return shaped


def _is_production_mode() -> bool:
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


def _send_otp_delivery(email: str, code: str, expires_at: datetime.datetime):
    """
    Delivers the login OTP via Resend HTTPS API, webhook, or SMTP.
    Raises RuntimeError if delivery fails or is unconfigured in production.
    """
    is_prod = _is_production_mode()

    resend_api_key = (
        getattr(config, "RESEND_API_KEY", None)
        or os.getenv("RESEND_API_KEY")
        or ""
    ).strip()
    resend_from = (
        getattr(config, "SMTP_FROM", None)
        or os.getenv("SMTP_FROM")
        or getattr(config, "RESEND_FROM", None)
        or os.getenv("RESEND_FROM")
        or "Look Out <noreply@trylookout.app>"
    ).strip()

    if resend_api_key:
        try:
            payload = json.dumps({
                "from": resend_from,
                "to": [email],
                "subject": "Your Look Out Login Code",
                "text": (
                    f"Your Look Out login code is: {code}\n"
                    f"This code expires at {expires_at.isoformat()} UTC."
                ),
                "html": (
                    f"<p>Your Look Out login code is: <strong>{code}</strong></p>"
                    f"<p>This code expires at {expires_at.isoformat()} UTC.</p>"
                ),
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.resend.com/emails",
                data=payload,
                headers={
                    "Authorization": f"Bearer {resend_api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "LookOut/1.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                if 200 <= resp.status < 300:
                    return
                raise RuntimeError(f"Resend API returned HTTP {resp.status}")
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")
            print(f"Resend OTP delivery failed [{exc.code}]: {err_body}")
            if is_prod:
                raise RuntimeError("Failed to deliver OTP via Resend.") from exc
        except Exception as exc:
            print(f"Resend OTP delivery failed: {exc}")
            if is_prod:
                raise RuntimeError("Failed to deliver OTP via Resend.") from exc

    webhook_url = getattr(config, "OTP_WEBHOOK_URL", None) or os.getenv("OTP_WEBHOOK_URL")
    if webhook_url:
        try:
            body = json.dumps({
                "email": email,
                "otp": code,
                "expires_at": expires_at.isoformat(),
            }).encode("utf-8")
            req = urllib.request.Request(
                webhook_url,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "LookOut/1.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8):
                return
        except Exception as exc:
            print(f"OTP webhook delivery failed: {exc}")
            if is_prod:
                raise RuntimeError("Failed to deliver OTP via webhook.") from exc

    smtp_host = getattr(config, "SMTP_HOST", None) or os.getenv("SMTP_HOST")
    smtp_port = int(getattr(config, "SMTP_PORT", None) or os.getenv("SMTP_PORT") or 587)
    smtp_user = getattr(config, "SMTP_USER", None) or os.getenv("SMTP_USER")
    smtp_pass = getattr(config, "SMTP_PASSWORD", None) or os.getenv("SMTP_PASSWORD")
    smtp_from = getattr(config, "SMTP_FROM", None) or os.getenv("SMTP_FROM") or smtp_user
    use_tls = getattr(config, "SMTP_TLS", True)

    if smtp_host and smtp_from:
        try:
            msg = EmailMessage()
            msg["Subject"] = "Your Look Out Login Code"
            msg["From"] = smtp_from
            msg["To"] = email
            msg.set_content(
                f"Your Look Out login code is: {code}\n"
                f"This code expires at {expires_at.isoformat()} UTC."
            )
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                if use_tls:
                    server.starttls()
                if smtp_user and smtp_pass:
                    server.login(smtp_user, smtp_pass)
                server.send_message(msg)
            return
        except smtplib.SMTPRecipientsRefused as exc:
            print(f"SMTP OTP recipient rejected ({email}): {exc}")
            raise ValueError("Invalid or undeliverable recipient email address.") from exc
        except smtplib.SMTPResponseException as exc:
            msg_text = exc.smtp_error.decode("utf-8", errors="ignore") if isinstance(exc.smtp_error, bytes) else str(exc.smtp_error)
            print(f"SMTP OTP delivery rejected ({email}) [{exc.smtp_code}]: {msg_text}")
            if exc.smtp_code in (550, 551, 552, 553, 554):
                raise ValueError("Recipient email address was rejected by the mail server.") from exc
            raise RuntimeError("Temporary email delivery failure. Please try again.") from exc
        except Exception as exc:
            print(f"SMTP OTP delivery failed: {exc}")
            raise RuntimeError("Email delivery service error. Please try again.") from exc

    if is_prod:
        raise RuntimeError("Email delivery is not configured in production.")

    print(f"[DEV OTP] Email={email} Code={code} Expires={expires_at.isoformat()} UTC")


def _extract_session_token(
    authorization: Optional[str],
    cookie_token: Optional[str],
) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        if token:
            return token
    if cookie_token and cookie_token.strip():
        return cookie_token.strip()
    return None


def get_current_user(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    session_cookie: Optional[str] = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> dict:
    """Authenticates requests via Bearer token or HttpOnly session cookie."""
    raw_token = _extract_session_token(authorization, session_cookie)
    user = get_user_by_session_token(raw_token) if raw_token else None
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return user


def _resolve_bot_username() -> Optional[str]:
    username = (
        getattr(config, "TELEGRAM_BOT_USERNAME", None)
        or os.getenv("TELEGRAM_BOT_USERNAME")
        or ""
    ).strip().lstrip("@")
    return username or None


def _is_secure_cookie() -> bool:
    return _is_production_mode()


def _set_session_cookie(response: Response, token: str):
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=DEFAULT_SESSION_TTL_DAYS * 86400,
        httponly=True,
        secure=_is_secure_cookie(),
        samesite="lax",
        path="/",
    )


def _clear_session_cookie(response: Response):
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=_is_secure_cookie(),
        samesite="lax",
        path="/",
    )


def _prune_stale_scan_cooldowns(now_ts: float):
    stale_keys = [
        k for k, ts in _last_scan_trigger_ts.items()
        if now_ts - ts >= SCAN_NOW_COOLDOWN_SECONDS * 2
    ]
    for k in stale_keys:
        _last_scan_trigger_ts.pop(k, None)


def _resolve_schedule_fields(
    message_or_intent: str,
    target_url: str,
    eval_result: Optional[dict] = None,
    explicit_start: Optional[str] = None,
    explicit_end: Optional[str] = None,
    explicit_tz: Optional[str] = None,
) -> dict:
    if explicit_start and explicit_end and explicit_tz:
        return {
            "active_window_start": explicit_start,
            "active_window_end": explicit_end,
            "source_timezone": explicit_tz,
        }

    if not has_schedule_cues(message_or_intent):
        defaults = infer_default_schedule(target_url)
        return {
            "active_window_start": explicit_start or defaults["active_window_start"],
            "active_window_end": explicit_end or defaults["active_window_end"],
            "source_timezone": explicit_tz or defaults["source_timezone"],
        }

    if eval_result and eval_result.get("active_window_start") and eval_result.get("active_window_end") and eval_result.get("source_timezone"):
        return {
            "active_window_start": explicit_start or eval_result["active_window_start"],
            "active_window_end": explicit_end or eval_result["active_window_end"],
            "source_timezone": explicit_tz or eval_result["source_timezone"],
        }

    inferred = extract_watch_parameters(
        f"Intent: {message_or_intent} URL: {target_url}",
        target_url=target_url,
    ) or {}
    defaults = infer_default_schedule(target_url)
    return {
        "active_window_start": explicit_start or inferred.get("active_window_start") or defaults["active_window_start"],
        "active_window_end": explicit_end or inferred.get("active_window_end") or defaults["active_window_end"],
        "source_timezone": explicit_tz or inferred.get("source_timezone") or defaults["source_timezone"],
    }


@app.on_event("startup")
def on_startup():
    validate_fn = getattr(config, "validate_production_config", None)
    if callable(validate_fn):
        validate_fn()
    init_db()


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/auth/request-otp")
async def request_otp(payload: RequestOtpRequest):
    """Generates and sends a one-time login code to the user's email."""
    email_str = str(payload.email).strip().lower()
    if email_str.endswith((".example", ".invalid", ".localhost", ".test")) or email_str.endswith("@example.com"):
        raise HTTPException(status_code=400, detail="Please enter a real, deliverable email address.")

    otp_record = await asyncio.to_thread(create_email_otp, email_str)
    try:
        await asyncio.to_thread(
            _send_otp_delivery,
            otp_record["email"],
            otp_record["code"],
            otp_record["expires_at"],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    response = {
        "status": "otp_sent",
        "email": otp_record["email"],
        "expires_at": otp_record["expires_at"].isoformat() + "Z",
    }
    if not _is_production_mode() and os.getenv("EXPOSE_DEV_OTP", "").lower() == "true":
        response["dev_otp"] = otp_record["code"]
    return response


@app.post("/auth/verify-otp")
def verify_otp(payload: VerifyOtpRequest, response: Response):
    """Verifies the email OTP and issues a session cookie plus bearer token."""
    user = verify_and_consume_email_otp(str(payload.email), payload.code)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired OTP code.")

    session = create_user_session(user["id"])
    _set_session_cookie(response, session["token"])

    return {
        "status": "authenticated",
        "access_token": session["token"],
        "token_type": "bearer",
        "expires_at": session["expires_at"].isoformat() + "Z",
        "user": {
            "id": user["id"],
            "email": user.get("email"),
            "email_verified": bool(user.get("email_verified")),
            "telegram_linked": user.get("telegram_id") is not None,
            "telegram_enabled": bool(user.get("telegram_enabled")),
            "email_enabled": bool(user.get("email_enabled")),
        },
    }


@app.get("/auth/me")
def get_me(current_user: dict = Depends(get_current_user)):
    """Returns the currently authenticated user profile and linked channel status."""
    return {
        "authenticated": True,
        "user": {
            "id": current_user["id"],
            "email": current_user.get("email"),
            "email_verified": bool(current_user.get("email_verified")),
            "telegram_linked": current_user.get("telegram_id") is not None,
            "telegram_enabled": bool(current_user.get("telegram_enabled")),
            "email_enabled": bool(current_user.get("email_enabled")),
        },
    }


@app.post("/auth/logout")
def logout(
    response: Response,
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    session_cookie: Optional[str] = Cookie(default=None, alias=SESSION_COOKIE_NAME),
):
    """Revokes the active session token and clears the session cookie."""
    raw_token = _extract_session_token(authorization, session_cookie)
    if raw_token:
        revoke_user_session(raw_token)
    _clear_session_cookie(response)
    return {"status": "logged_out"}


@app.post("/auth/telegram/link")
def generate_telegram_link(current_user: dict = Depends(get_current_user)):
    """Generates a single-use Telegram deep-link token for the authenticated user."""
    link_info = create_telegram_link_token(current_user["id"])
    bot_username = _resolve_bot_username()
    deep_link = (
        f"https://t.me/{bot_username}?start={link_info['token']}"
        if bot_username
        else None
    )
    return {
        "status": "link_generated",
        "link_token": link_info["token"],
        "deep_link": deep_link,
        "bot_username": bot_username,
        "expires_at": link_info["expires_at"].isoformat() + "Z",
    }


@app.post("/chat/intake")
async def chat_intake(
    payload: ChatIntakeRequest,
    current_user: dict = Depends(get_current_user),
):
    """Validates intent, optionally verifies URL in parallel, and creates a watch if capacity allows."""
    user_id = current_user["id"]
    url_match = re.search(r"(https?://[^\s]+)", payload.message)
    candidate_url = (payload.url or (url_match.group(1) if url_match else "")).strip()

    if candidate_url:
        within_limit, eval_result, url_check_result = await asyncio.gather(
            asyncio.to_thread(check_user_limit, user_id),
            asyncio.to_thread(validate_and_format_intent, payload.message),
            asyncio.to_thread(check_url_with_protection, candidate_url),
        )
    else:
        within_limit, eval_result = await asyncio.gather(
            asyncio.to_thread(check_user_limit, user_id),
            asyncio.to_thread(validate_and_format_intent, payload.message),
        )
        url_check_result = None

    if not eval_result.get("is_valid"):
        return {
            "status": "rejected",
            "reason": eval_result.get("reason") or "Intent did not pass validation.",
            "within_active_limit": within_limit,
            "max_active_watches": config.MAX_ACTIVE_WATCHES_PER_USER,
        }

    clean_intent = eval_result.get("formatted_intent") or payload.message.strip()

    if not candidate_url:
        return {
            "status": "needs_url",
            "formatted_intent": clean_intent,
            "within_active_limit": within_limit,
            "max_active_watches": config.MAX_ACTIVE_WATCHES_PER_USER,
        }

    ok, checked_url_or_err, protection = url_check_result
    if not ok:
        raise HTTPException(status_code=400, detail=checked_url_or_err)

    if not within_limit:
        raise HTTPException(
            status_code=409,
            detail=f"Active watch limit reached ({config.MAX_ACTIVE_WATCHES_PER_USER}/{config.MAX_ACTIVE_WATCHES_PER_USER}). Pause or delete an active watch first.",
        )

    schedule_info = await asyncio.to_thread(
        _resolve_schedule_fields,
        payload.message,
        checked_url_or_err,
        eval_result,
    )
    protection_warning = _build_protection_warning(protection)

    try:
        watch_id = await asyncio.to_thread(
            add_new_watch,
            user_id=user_id,
            intent=clean_intent,
            target_url=checked_url_or_err,
            active_window_start=schedule_info.get("active_window_start"),
            active_window_end=schedule_info.get("active_window_end"),
            source_timezone=schedule_info.get("source_timezone"),
            protection_provider=protection_warning["provider"] if protection_warning else None,
            protection_status_code=protection_warning["status_code"] if protection_warning else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    trigger_daemon_wake()

    return {
        "status": "created",
        "watch_id": watch_id,
        "formatted_intent": clean_intent,
        "target_url": checked_url_or_err,
        "protection_warning": protection_warning,
        "schedule": {
            "active_window_start": schedule_info.get("active_window_start"),
            "active_window_end": schedule_info.get("active_window_end"),
            "source_timezone": schedule_info.get("source_timezone"),
        },
    }


@app.get("/watches")
def list_watches(current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    raw_watches = get_user_prompts(user_id)
    shaped_watches = [_shape_watch(w) for w in raw_watches]
    active_count = sum(1 for w in shaped_watches if w.get("is_active") == 1)
    max_active = config.MAX_ACTIVE_WATCHES_PER_USER

    return {
        "active_count": active_count,
        "paused_count": len(shaped_watches) - active_count,
        "total_count": len(shaped_watches),
        "max_active_watches": max_active,
        "can_create_active": active_count < max_active,
        "watches": shaped_watches,
    }


@app.post("/watches")
async def create_watch(
    payload: CreateWatchRequest,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]

    within_limit, url_check_result = await asyncio.gather(
        asyncio.to_thread(check_user_limit, user_id),
        asyncio.to_thread(check_url_with_protection, payload.target_url.strip()),
    )

    if not within_limit:
        raise HTTPException(
            status_code=409,
            detail=f"Active watch limit reached ({config.MAX_ACTIVE_WATCHES_PER_USER}/{config.MAX_ACTIVE_WATCHES_PER_USER}).",
        )

    ok, checked_url_or_err, protection = url_check_result
    if not ok:
        raise HTTPException(status_code=400, detail=checked_url_or_err)

    schedule_info = await asyncio.to_thread(
        _resolve_schedule_fields,
        payload.intent.strip(),
        checked_url_or_err,
        None,
        payload.active_window_start,
        payload.active_window_end,
        payload.source_timezone,
    )
    protection_warning = _build_protection_warning(protection)

    try:
        watch_id = await asyncio.to_thread(
            add_new_watch,
            user_id=user_id,
            intent=payload.intent.strip(),
            target_url=checked_url_or_err,
            active_window_start=schedule_info.get("active_window_start"),
            active_window_end=schedule_info.get("active_window_end"),
            source_timezone=schedule_info.get("source_timezone"),
            protection_provider=protection_warning["provider"] if protection_warning else None,
            protection_status_code=protection_warning["status_code"] if protection_warning else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    trigger_daemon_wake()
    return {
        "status": "created",
        "watch_id": watch_id,
        "protection_warning": protection_warning,
    }


SCAN_NOW_COOLDOWN_SECONDS = 300  # 5 minutes per watch
_last_scan_trigger_ts: dict[tuple[int, int], float] = {}


@app.post("/watches/{watch_id}/scan")
def scan_watch_now(
    watch_id: int,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]

    watches = get_user_prompts(user_id)
    watch = next((w for w in watches if w.get("id") == watch_id), None)
    if not watch:
        raise HTTPException(status_code=404, detail="Watch not found.")

    now_ts = time.monotonic()
    _prune_stale_scan_cooldowns(now_ts)
    key = (user_id, watch_id)
    last_ts = _last_scan_trigger_ts.get(key)
    if last_ts is not None:
        elapsed = now_ts - last_ts
        if elapsed < SCAN_NOW_COOLDOWN_SECONDS:
            retry_after = int(SCAN_NOW_COOLDOWN_SECONDS - elapsed)
            raise HTTPException(
                status_code=429,
                detail=f"Scan Now rate limited. Try again in {retry_after} seconds.",
            )

    last_check = watch.get("last_checked_at") or watch.get("last_scraped_at")
    if isinstance(last_check, datetime.datetime):
        now_utc = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
        db_elapsed = (now_utc - last_check).total_seconds()
        if 0 <= db_elapsed < SCAN_NOW_COOLDOWN_SECONDS:
            retry_after = int(SCAN_NOW_COOLDOWN_SECONDS - db_elapsed)
            raise HTTPException(
                status_code=429,
                detail=f"Scan Now rate limited. Try again in {retry_after} seconds.",
            )

    if not trigger_watch_now(user_id, watch_id):
        raise HTTPException(status_code=404, detail="Watch not found.")

    _last_scan_trigger_ts[key] = now_ts
    trigger_daemon_wake()
    return {"status": "queued", "watch_id": watch_id, "cooldown_seconds": SCAN_NOW_COOLDOWN_SECONDS}


@app.post("/watches/{watch_id}/confirm-active")
def confirm_watch_still_active(
    watch_id: int,
    current_user: dict = Depends(get_current_user),
):
    """Confirms a watch is still wanted during/after the 25-day check-in lifecycle."""
    user_id = current_user["id"]
    watches = get_user_prompts(user_id)
    watch = next((w for w in watches if w.get("id") == watch_id), None)
    if not watch:
        raise HTTPException(status_code=404, detail="Watch not found.")

    was_active = watch.get("is_active") == 1
    if not was_active and not check_user_limit(user_id):
        raise HTTPException(
            status_code=409,
            detail=f"Active watch limit reached ({config.MAX_ACTIVE_WATCHES_PER_USER}/{config.MAX_ACTIVE_WATCHES_PER_USER}).",
        )

    if not confirm_watch_active(user_id, watch_id):
        raise HTTPException(status_code=404, detail="Watch not found.")

    trigger_daemon_wake()
    return {"status": "confirmed_active", "watch_id": watch_id}


@app.post("/watches/{watch_id}/pause")
def pause_single_watch(
    watch_id: int,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]

    if not pause_prompt(user_id, watch_id):
        raise HTTPException(status_code=404, detail="Watch not found.")

    return {"status": "paused", "watch_id": watch_id}


@app.post("/watches/{watch_id}/resume")
def resume_single_watch(
    watch_id: int,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]

    if not check_user_limit(user_id):
        raise HTTPException(
            status_code=409,
            detail=f"Active watch limit reached ({config.MAX_ACTIVE_WATCHES_PER_USER}/{config.MAX_ACTIVE_WATCHES_PER_USER}).",
        )

    if not resume_prompt(user_id, watch_id):
        raise HTTPException(status_code=404, detail="Watch not found.")

    trigger_daemon_wake()
    return {"status": "active", "watch_id": watch_id}


@app.patch("/watches/{watch_id}/schedule")
def patch_watch_schedule(
    watch_id: int,
    payload: ScheduleUpdateRequest,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]

    try:
        updated = update_watch_schedule(
            user_id=user_id,
            prompt_id=watch_id,
            active_window_start=payload.active_window_start,
            active_window_end=payload.active_window_end,
            source_timezone=payload.source_timezone,
            next_scrape_at=payload.next_scrape_at,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if not updated:
        raise HTTPException(status_code=404, detail="Watch not found.")

    trigger_daemon_wake()
    return {"status": "updated", "watch_id": watch_id}


@app.delete("/watches/{watch_id}")
def remove_single_watch(
    watch_id: int,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]

    if not delete_watch(user_id, watch_id):
        raise HTTPException(status_code=404, detail="Watch not found.")

    return {"status": "deleted", "watch_id": watch_id}


@app.get("/watches/{watch_id}/history")
def read_watch_history(
    watch_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]
    watches = get_user_prompts(user_id)
    watch = next((w for w in watches if w.get("id") == watch_id), None)
    if not watch:
        raise HTTPException(status_code=404, detail="Watch not found.")

    history = get_watch_history(user_id, watch_id, limit=limit)
    shaped_history = [_shape_history_entry(item) for item in history]
    return {
        "watch_id": watch_id,
        "has_locked_baseline": bool(watch.get("initial_baseline_text")),
        "locked_baseline_text": watch.get("initial_baseline_text"),
        "count": len(shaped_history),
        "history": shaped_history,
    }


@app.get("/alerts")
def list_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]
    raw_alerts = get_user_alerts(user_id, limit=limit)
    shaped_alerts = [_shape_alert_entry(item) for item in raw_alerts]
    return {
        "count": len(shaped_alerts),
        "alerts": shaped_alerts,
    }


@app.get("/settings/notifications")
def read_notification_settings(current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]
    settings = get_user_notification_settings(user_id)
    if not settings:
        raise HTTPException(status_code=404, detail="User settings not found.")
    return _shape_notification_settings(settings)


@app.patch("/settings/notifications")
def patch_notification_settings(
    payload: NotificationSettingsRequest,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]
    if payload.telegram_enabled and current_user.get("telegram_id") is None:
        raise HTTPException(
            status_code=400,
            detail="Link your Telegram account via /auth/telegram/link before enabling Telegram alerts.",
        )

    updated = update_user_notification_settings(
        user_id=user_id,
        telegram_enabled=payload.telegram_enabled,
        email=payload.email,
        email_verified=payload.email_verified,
        email_enabled=payload.email_enabled,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="User settings not found.")
    return _shape_notification_settings(updated)


@app.post("/issues")
async def submit_issue(
    payload: IssueCreateRequest,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["id"]
    issue = await asyncio.to_thread(
        create_issue_report,
        user_id=user_id,
        category=payload.category.strip(),
        message=payload.message.strip(),
        prompt_id=payload.prompt_id,
    )
    await asyncio.to_thread(_dispatch_admin_issue_alert, issue, current_user)
    return {"status": "submitted", "issue": issue}

