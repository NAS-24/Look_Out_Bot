"""
Look Out - Core Engine Loop (Phase 4.1: Bugfixes & Stability)
Event-driven scheduler that sleeps securely to preserve DB compute.
"""
import datetime
import os
import smtplib
import sys
import time
from email.message import EmailMessage

import pytz
import requests

# Ensure config is accessible
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.append(ROOT_DIR)

import config
from database.manager import (
    create_alert,
    get_due_prompts,
    get_latest_hash,
    get_next_scrape_deadline,
    get_previous_text,
    get_user_notification_settings,
    increment_failure,
    pause_prompt,
    record_watch_check,
    reset_failure,
    save_scrape_history,
    update_next_scrape_time,
)
from intelligence.evaluator import evaluate_diff, evaluate_first_scan
from scraper.cleaner import sanitize_html
from scraper.engine import fetch_html
from utils.hasher import generate_hash

FLAG_FILE = os.path.join(ROOT_DIR, "wake_daemon.flag")


def _parse_bool(val, default: bool = True) -> bool:
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ("1", "true", "yes", "on")


def send_telegram_message(chat_id: int, text: str) -> bool:
    """Pushes the LLM summary directly to the user's phone. Returns True if successful."""
    if not chat_id or not config.TELEGRAM_BOT_TOKEN:
        return False
    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": chat_id, "text": text}
    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        return True
    except Exception as e:
        print(f"  -> ERROR: Failed to send Telegram message: {e}")
        return False


def send_email_alert(to_email: str, subject: str, body: str) -> bool:
    """Sends alert email via Resend HTTPS API (when RESEND_API_KEY is set) or SMTP."""
    if not to_email:
        return False

    from_email = (
        getattr(config, "SMTP_FROM", None)
        or os.getenv("SMTP_FROM")
        or getattr(config, "RESEND_FROM", None)
        or os.getenv("RESEND_FROM")
        or getattr(config, "FROM_EMAIL", None)
        or os.getenv("FROM_EMAIL")
        or getattr(config, "SMTP_USER", None)
        or os.getenv("SMTP_USER")
        or "Look Out <noreply@trylookout.app>"
    ).strip()

    resend_api_key = (
        getattr(config, "RESEND_API_KEY", None)
        or os.getenv("RESEND_API_KEY")
        or ""
    ).strip()

    if resend_api_key:
        try:
            resp = requests.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {resend_api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "LookOut/1.0",
                },
                json={
                    "from": from_email,
                    "to": [to_email],
                    "subject": subject,
                    "text": body,
                },
                timeout=10,
            )
            resp.raise_for_status()
            return True
        except Exception as e:
            print(f"  -> ERROR: Failed to send email via Resend API: {e}")
            return False

    smtp_host = getattr(config, "SMTP_HOST", None) or os.getenv("SMTP_HOST")
    smtp_port = int(getattr(config, "SMTP_PORT", None) or os.getenv("SMTP_PORT", "587"))
    smtp_user = getattr(config, "SMTP_USER", None) or os.getenv("SMTP_USER")
    smtp_pass = (
        getattr(config, "SMTP_PASSWORD", None)
        or os.getenv("SMTP_PASSWORD")
        or getattr(config, "SMTP_PASS", None)
        or os.getenv("SMTP_PASS")
    )
    use_tls = _parse_bool(
        getattr(config, "SMTP_TLS", None) if getattr(config, "SMTP_TLS", None) is not None else os.getenv("SMTP_TLS"),
        default=True,
    )

    if not smtp_host or not from_email:
        print("  -> INFO: Email delivery skipped (Resend/SMTP not configured).")
        return False

    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = from_email
        msg["To"] = to_email
        msg.set_content(body)

        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            if use_tls:
                server.starttls()
            if smtp_user and smtp_pass:
                server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"  -> ERROR: Failed to send SMTP email: {e}")
        return False




def send_sms_alert(phone_number: str, text: str) -> bool:
    """Sends SMS alert via configured SMS webhook if user opted in."""
    if not phone_number:
        return False

    sms_webhook = getattr(config, "SMS_ALERT_WEBHOOK_URL", None) or os.getenv("SMS_ALERT_WEBHOOK_URL")
    if not sms_webhook:
        print("  -> INFO: SMS delivery skipped (no SMS webhook configured).")
        return False

    try:
        resp = requests.post(
            sms_webhook,
            json={"to": phone_number, "message": text[:1600]},
            timeout=10,
        )
        resp.raise_for_status()
        return True
    except Exception as e:
        print(f"  -> ERROR: Failed to send SMS alert: {e}")
        return False


def dispatch_user_alerts(prompt: dict, plain_text: str, subject: str = "Look Out Alert",
                         summary: str = None) -> bool:
    """Dispatches alerts only to channels the user explicitly opted into and logs them."""
    prompt_id = prompt.get("id")
    user_id = prompt.get("user_id")
    telegram_id = prompt.get("telegram_id")
    alert_summary = summary or plain_text
    settings = get_user_notification_settings(user_id) if user_id else None

    if not settings:
        sent = send_telegram_message(telegram_id, plain_text)
        if user_id:
            create_alert(user_id, prompt_id, "telegram", alert_summary, sent)
        return sent

    delivered = False

    if settings.get("telegram_enabled"):
        sent = send_telegram_message(telegram_id, plain_text)
        create_alert(user_id, prompt_id, "telegram", alert_summary, sent)
        if sent:
            delivered = True

    if settings.get("email_enabled") and settings.get("email"):
        sent = send_email_alert(settings["email"], subject, plain_text)
        create_alert(user_id, prompt_id, "email", alert_summary, sent)
        if sent:
            delivered = True

    if settings.get("sms_enabled") and settings.get("phone_number"):
        sent = send_sms_alert(settings["phone_number"], plain_text)
        create_alert(user_id, prompt_id, "sms", alert_summary, sent)
        if sent:
            delivered = True

    if not delivered and not any([
        settings.get("telegram_enabled"),
        settings.get("email_enabled"),
        settings.get("sms_enabled"),
    ]):
        print("  -> INFO: No alert channels enabled for this user.")

    return delivered


def pause_prompt_in_db(prompt_id: int, user_id: int):
    """Pauses a watch through database.manager so connection/rollback handling stays unified."""
    pause_prompt(user_id, prompt_id)


def _coerce_time(val) -> datetime.time | None:
    if val is None or isinstance(val, datetime.time):
        return val
    if isinstance(val, str):
        for fmt in ("%H:%M:%S", "%H:%M"):
            try:
                return datetime.datetime.strptime(val.strip(), fmt).time()
            except ValueError:
                continue
    return None


def calculate_next_scrape_time(source_timezone, start_time, end_time) -> datetime.datetime:
    """Calculates dynamic intervals based on active business hours."""
    tz_name = source_timezone or "UTC"
    try:
        tz = pytz.timezone(tz_name)
    except pytz.UnknownTimeZoneError:
        tz = pytz.UTC

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_local = now_utc.astimezone(tz)
    current_local_time = now_local.time()

    interval_hours = 1
    parsed_start = _coerce_time(start_time)
    parsed_end = _coerce_time(end_time)

    if parsed_start and parsed_end:
        if parsed_start < parsed_end:
            is_active = parsed_start <= current_local_time <= parsed_end
        else:
            is_active = current_local_time >= parsed_start or current_local_time <= parsed_end

        interval_hours = 1 if is_active else 3

    next_scrape = (now_utc + datetime.timedelta(hours=interval_hours)).replace(tzinfo=None)
    return next_scrape


def _clear_wake_flag_if_present() -> bool:
    if os.path.exists(FLAG_FILE):
        try:
            os.remove(FLAG_FILE)
        except OSError:
            pass
        return True
    return False


def interruptible_sleep(duration_seconds: float):
    """
    Sleeps for the required time but checks the local disk for a wake flag every 2 seconds.
    This uses ZERO database compute while remaining instantly responsive to API/bot triggers.
    """
    if duration_seconds <= 0:
        _clear_wake_flag_if_present()
        return

    print(f"Going into deep sleep for {int(duration_seconds)} seconds...")
    deadline = time.monotonic() + duration_seconds

    while True:
        if _clear_wake_flag_if_present():
            print("\n[!] Interrupt flag detected! Waking daemon early to recalculate min-heap.")
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(2.0, remaining))


def process_prompt(prompt) -> str:
    """Handles the scrape, diff, and evaluation for a single active watch. Returns check status."""
    prompt_id = prompt["id"]
    user_id = prompt.get("user_id")
    target_url = prompt["target_url"]
    intent = prompt["intent"]

    print(f"\n[Prompt {prompt_id}] Intent: '{intent}'")

    raw_html = fetch_html(target_url)
    clean_text = sanitize_html(raw_html)

    if not clean_text:
        print("  -> ERROR: Failed to extract text.")

        fail_count = increment_failure(prompt_id)
        print(f"  -> Consecutive failures for Watch {prompt_id}: {fail_count}/3")

        if fail_count >= 3:
            print("  -> [!!!] CIRCUIT BREAKER TRIPPED. Pausing watch.")
            msg = (
                f"Look Out Alert\n\n"
                f"I couldn't read your target page the last 3 times I checked it. "
                f"The site might be blocking me or permanently offline.\n\n"
                f"URL: {target_url}\n\n"
                f"This watch has been paused. Use /resume {prompt_id} if you want me to try again later."
            )
            dispatch_user_alerts(prompt, msg, subject="Look Out: Watch Paused After Failures",
                                 summary="Watch auto-paused after 3 consecutive fetch failures.")
            pause_prompt_in_db(prompt_id, user_id=user_id)
            return "paused_error"

        return "error"

    current_hash = generate_hash(clean_text)
    last_hash = get_latest_hash(prompt_id)

    # 1. Check physical match (do NOT append to scrape_history when unchanged)
    if last_hash == current_hash:
        reset_failure(prompt_id)
        print("  -> Result: HASH IDENTICAL. Page structure has not changed.")
        record_watch_check(prompt_id, status="unchanged", scraped=False)
        return "unchanged"

    # 2. THE DAY ZERO SCAN (First Run)
    if last_hash is None:
        print("  -> Result: FIRST RUN. Checking if target information is already present...")
        evaluation = evaluate_first_scan(intent, clean_text)

        if evaluation.get("error"):
            print("  -> LLM Error on first scan. Skipping baseline save to retry later.")
            record_watch_check(prompt_id, status="llm_error", scraped=False)
            return "llm_error"

        if evaluation.get("is_meaningful"):
            print("  -> [!!!] TARGET ALREADY MET ON FIRST SCAN [!!!]")
            summary = evaluation.get("summary")

            message_body = (
                f"Look Out Update (Found on Initial Scan!)\n\n"
                f"URL: {target_url}\n\n"
                f"Summary: {summary}\n\n"
                f"This watch has been auto-paused."
            )

            msg_sent = dispatch_user_alerts(prompt, message_body, subject="Look Out: Target Found",
                                            summary=summary)

            if msg_sent:
                reset_failure(prompt_id)
                save_scrape_history(prompt_id, current_hash, clean_text)
                pause_prompt_in_db(prompt_id, user_id=user_id)
                return "triggered_paused"
            else:
                print("  -> Alert delivery failed or no channel enabled! Keeping watch active and baseline unacknowledged to retry next cycle.")
                record_watch_check(prompt_id, status="triggered_pending", scraped=False)
                return "triggered_pending"
        else:
            print("  -> Target info not present yet. Establishing baseline memory cache.")
            reset_failure(prompt_id)
            save_scrape_history(prompt_id, current_hash, clean_text)
            return "baseline_saved"

    # 3. THE STANDARD DIFF SCAN
    print("  -> Physical change detected. Fetching previous data for LLM evaluation...")
    old_text = get_previous_text(prompt_id)

    # The Relative Length Guard
    if old_text and len(clean_text) < (0.2 * len(old_text)):
        print(f"  -> [!] MASSIVE DROP-OFF: New text is {len(clean_text)} chars, old was {len(old_text)}. Treating as blocked interstitial.")

        fail_count = increment_failure(prompt_id)
        print(f"  -> Consecutive failures for Watch {prompt_id}: {fail_count}/3")

        if fail_count >= 3:
            print("  -> [!!!] CIRCUIT BREAKER TRIPPED. Pausing watch.")
            msg = (
                f"Look Out Alert\n\n"
                f"I couldn't read your target page the last 3 times I checked it. "
                f"The site might be blocking me or permanently offline.\n\n"
                f"URL: {target_url}\n\n"
                f"This watch has been paused. Use /resume {prompt_id} if you want me to try again later."
            )
            dispatch_user_alerts(prompt, msg, subject="Look Out: Watch Paused After Failures",
                                 summary="Watch auto-paused after repeated content drop-off.")
            pause_prompt_in_db(prompt_id, user_id=user_id)
            return "paused_drop"

        return "drop_error"

    evaluation = evaluate_diff(intent, old_text, clean_text)

    if evaluation.get("error"):
        print("  -> LLM Error. Keeping old baseline and retrying later.")
        record_watch_check(prompt_id, status="llm_error", scraped=False)
        return "llm_error"

    if evaluation.get("is_meaningful"):
        print("  -> [!!!] MEANINGFUL CHANGE CONFIRMED BY LLM [!!!]")
        summary = evaluation.get("summary")

        message_body = (
            f"Look Out Update\n\n"
            f"URL: {target_url}\n\n"
            f"Summary: {summary}\n\n"
            f"This watch has been auto-paused."
        )
        msg_sent = dispatch_user_alerts(prompt, message_body, subject="Look Out: Meaningful Change Detected",
                                        summary=summary)

        if msg_sent:
            reset_failure(prompt_id)
            save_scrape_history(prompt_id, current_hash, clean_text)
            pause_prompt_in_db(prompt_id, user_id=user_id)
            return "triggered_paused"
        else:
            print("  -> Alert delivery failed or no channel enabled! Keeping old baseline so we retry next cycle.")
            record_watch_check(prompt_id, status="triggered_pending", scraped=False)
            return "triggered_pending"
    else:
        print("  -> Result: Change categorized as superficial noise by LLM. Staying silent.")
        reset_failure(prompt_id)
        save_scrape_history(prompt_id, current_hash, clean_text)
        return "noise_saved"


def run_daemon():
    """Main min-heap loop."""
    validate_fn = getattr(config, "validate_production_config", None)
    if callable(validate_fn):
        validate_fn()

    print("Starting Look Out Daemon Autopilot (Min-Heap Scheduler). Press Ctrl+C to stop.")
    _clear_wake_flag_if_present()

    while True:
        try:
            due_prompts = get_due_prompts()

            for prompt in due_prompts:
                status = "error"
                try:
                    status = process_prompt(prompt)
                except Exception as process_error:
                    print(f"  -> Critical Error processing prompt {prompt['id']}: {process_error}")
                    record_watch_check(prompt["id"], status="error", scraped=False)
                    status = "error"

                next_time = calculate_next_scrape_time(
                    prompt["source_timezone"],
                    prompt["active_window_start"],
                    prompt["active_window_end"],
                )
                update_next_scrape_time(prompt["id"], next_time, status=status)
                print(f"  -> Next scrape scheduled for: {next_time} UTC")

            next_deadline = get_next_scrape_deadline()

            if next_deadline is None:
                interruptible_sleep(3600)
            else:
                now_utc = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
                sleep_seconds = (next_deadline - now_utc).total_seconds()

                if sleep_seconds > 0:
                    interruptible_sleep(sleep_seconds)
                else:
                    time.sleep(1)

        except Exception as e:
            print(f"Daemon Loop Error: {e}")
            time.sleep(10)


if __name__ == "__main__":
    run_daemon()