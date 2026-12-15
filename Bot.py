"""
Look Out - Telegram Interface
Handles incoming texts, routes them through the LLM Guardrail, and saves them to the DB.
"""
import asyncio
import os
import re
import sys
import urllib.parse
import urllib.request

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

# Load local modules
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.append(ROOT_DIR)

import config
from database.manager import (
    add_new_watch,
    check_user_limit,
    consume_telegram_link_token,
    create_issue_report,
    delete_all_user_watches,
    delete_watch,
    get_or_create_user,
    get_user_notification_settings,
    get_user_prompts,
    get_watch_history,
    pause_all_user_watches,
    pause_prompt,
    resume_prompt,
    trigger_watch_now,
    update_user_notification_settings,
    update_watch_schedule,
)
from intelligence.evaluator import extract_watch_parameters
from intelligence.guard import validate_and_format_intent
from utils.url_check import check_url

# Define state for the conversation
WAITING_FOR_URL = 1
WAKE_FLAG_PATH = os.path.join(ROOT_DIR, "wake_daemon.flag")
MAX_TELEGRAM_MSG_LEN = 3800


async def _send_chunked(update: Update, text: str):
    if not update or not update.message:
        return
    if len(text) <= MAX_TELEGRAM_MSG_LEN:
        await update.message.reply_text(text)
        return
    for i in range(0, len(text), MAX_TELEGRAM_MSG_LEN):
        await update.message.reply_text(text[i : i + MAX_TELEGRAM_MSG_LEN])


def trigger_daemon_wake():
    """Creates a local flag file to instantly wake the sleeping daemon."""
    try:
        with open(WAKE_FLAG_PATH, "w", encoding="utf-8"):
            pass
        print("  -> Wake flag created for the background daemon.")
    except Exception as e:
        print(f"  -> Failed to create wake flag: {e}")


def notify_admin_issue(issue: dict, telegram_id: int | None):
    """Forwards user issue reports to admin Telegram if configured."""
    summary = (
        f"New Look Out Issue #{issue.get('id')}\n"
        f"Category: {issue.get('category')}\n"
        f"From Telegram ID: {telegram_id if telegram_id is not None else 'N/A (Web)'}\n"
        f"Watch ID: {issue.get('prompt_id') or 'N/A'}\n"
        f"Message: {issue.get('message')}"
    )

    admin_chat_id = (
        getattr(config, "ADMIN_TELEGRAM_CHAT_ID", None)
        or os.getenv("ADMIN_TELEGRAM_CHAT_ID")
        or ""
    ).strip()
    bot_token = (getattr(config, "TELEGRAM_BOT_TOKEN", None) or "").strip()
    if admin_chat_id and bot_token:
        try:
            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            payload = urllib.parse.urlencode({"chat_id": admin_chat_id, "text": summary}).encode("utf-8")
            req = urllib.request.Request(url, data=payload, method="POST")
            with urllib.request.urlopen(req, timeout=5):
                pass
        except Exception as e:
            print(f"  -> Failed to forward issue to admin Telegram: {e}")


async def _create_watch_for_user(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    user_id: int,
    intent: str,
    target_url: str,
) -> bool:
    """Infers schedule, re-checks watch capacity, and inserts the watch safely."""
    await update.message.reply_text("Configuring dynamic active windows based on target URL...")

    schedule_info = await asyncio.to_thread(
        extract_watch_parameters, f"Intent: {intent} URL: {target_url}"
    ) or {}

    tz = schedule_info.get("source_timezone")
    window_start = schedule_info.get("active_window_start")
    window_end = schedule_info.get("active_window_end")

    try:
        await asyncio.to_thread(
            add_new_watch, user_id, intent, target_url, window_start, window_end, tz
        )
    except ValueError as exc:
        err_text = str(exc)
        if "limit reached" in err_text.lower():
            await update.message.reply_text("You have reached your limit of active watches. Please pause one first.")
            return False
        try:
            await asyncio.to_thread(add_new_watch, user_id, intent, target_url)
        except ValueError as fallback_exc:
            await update.message.reply_text(f"Could not save watch: {fallback_exc}")
            return False

    trigger_daemon_wake()
    context.user_data.clear()

    await update.message.reply_text(
        "Link verified. I am now actively monitoring this URL for your intent in the background.\n\n"
        "You can close this chat. I will text you only when something meaningful happens."
    )
    return True


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Answers /start, including single-use deep-link tokens (/start <token>) to link Telegram."""
    context.user_data.clear()

    if context.args:
        raw_token = context.args[0].strip()
        telegram_id = update.message.from_user.id
        result = await asyncio.to_thread(consume_telegram_link_token, raw_token, telegram_id)

        if result.get("ok"):
            linked_user = result.get("user") or {}
            email_info = f" ({linked_user['email']})" if linked_user.get("email") else ""
            await update.message.reply_text(
                f"Your Telegram account is now linked to Look Out{email_info}.\n"
                "Telegram alerts are enabled for your account."
            )
        else:
            error_msg = result.get("error") or "Could not link Telegram account."
            await update.message.reply_text(f"Link failed: {error_msg}")
        return ConversationHandler.END

    await update.message.reply_text(
        "Look Out Daemon is online.\n\n"
        "What do you want me to monitor for you? (e.g., 'Watch for Flipkart GRiD 8.0 registrations')"
    )
    return ConversationHandler.END


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancels an in-progress watch setup conversation."""
    context.user_data.clear()
    await update.message.reply_text("Watch setup cancelled.")
    return ConversationHandler.END


async def handle_intent(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Receives the raw intent, checks limits, and runs it through Groq."""
    telegram_id = update.message.from_user.id
    raw_text = update.message.text

    await update.message.reply_text("Analyzing your request...")

    user_id = await asyncio.to_thread(get_or_create_user, telegram_id)
    within_limit = await asyncio.to_thread(check_user_limit, user_id)
    if not within_limit:
        await update.message.reply_text("You have reached your limit of active watches. Please pause one first.")
        return ConversationHandler.END

    eval_result = await asyncio.to_thread(validate_and_format_intent, raw_text)

    if not eval_result.get("is_valid"):
        await update.message.reply_text(f"Request rejected: {eval_result.get('reason')}")
        return ConversationHandler.END

    clean_intent = eval_result.get("formatted_intent")

    url_match = re.search(r"(https?://[^\s]+)", raw_text)

    if url_match:
        extracted_url = url_match.group(1)
        await update.message.reply_text(f"Intent approved: '{clean_intent}'\nURL detected! Fast-tracking setup...")

        ok, result = await asyncio.to_thread(check_url, extracted_url)
        if not ok:
            await update.message.reply_text(f"{result}\n\nPlease reply with a valid URL to continue.")
            context.user_data["intent"] = clean_intent
            return WAITING_FOR_URL

        await _create_watch_for_user(update, context, user_id, clean_intent, result)
        return ConversationHandler.END

    context.user_data["intent"] = clean_intent

    await update.message.reply_text(
        f"Intent approved: '{clean_intent}'\n\n"
        "Since I am in V1 mode, please reply with the exact URL you want me to monitor."
    )
    return WAITING_FOR_URL


async def handle_url(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Receives the URL from the user, infers the schedule, and locks it into the database."""
    ok, result = await asyncio.to_thread(check_url, update.message.text)
    if not ok:
        await update.message.reply_text(f"{result}\n\nSend a different link, or type /cancel to stop.")
        return WAITING_FOR_URL

    target_url = result
    intent = context.user_data.get("intent")
    telegram_id = update.message.from_user.id

    user_id = await asyncio.to_thread(get_or_create_user, telegram_id)
    await _create_watch_for_user(update, context, user_id, intent, target_url)
    return ConversationHandler.END


async def scan_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Triggers an immediate scan ('Scan Now') for a specific watch ID."""
    telegram_id = update.message.from_user.id
    user_id = await asyncio.to_thread(get_or_create_user, telegram_id)

    if not context.args:
        await update.message.reply_text("Please provide a watch ID. Example: /scan 2")
        return

    try:
        prompt_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("The ID must be a number.")
        return

    if await asyncio.to_thread(trigger_watch_now, user_id, prompt_id):
        trigger_daemon_wake()
        await update.message.reply_text(f"Watch #{prompt_id} queued for immediate scan.")
    else:
        await update.message.reply_text("Could not find a watch with that ID belonging to you.")


async def schedule_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Updates active time window/timezone for a watch: /schedule <id> <HH:MM> <HH:MM> [timezone]."""
    telegram_id = update.message.from_user.id
    user_id = await asyncio.to_thread(get_or_create_user, telegram_id)

    if len(context.args) < 3:
        await update.message.reply_text(
            "Usage: /schedule <ID> <START_HH:MM> <END_HH:MM> [TIMEZONE]\n"
            "Example: /schedule 2 09:00 18:00 Asia/Kolkata"
        )
        return

    try:
        prompt_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("The ID must be a number.")
        return

    start_time = context.args[1]
    end_time = context.args[2]
    tz = context.args[3] if len(context.args) >= 4 else None

    try:
        updated = await asyncio.to_thread(
            update_watch_schedule, user_id, prompt_id, start_time, end_time, tz
        )
    except ValueError as exc:
        await update.message.reply_text(f"Invalid schedule input: {exc}")
        return

    if updated:
        trigger_daemon_wake()
        await update.message.reply_text(
            f"Watch #{prompt_id} schedule updated to {start_time} - {end_time}"
            + (f" ({tz})" if tz else "")
            + "."
        )
    else:
        await update.message.reply_text("Could not find a watch with that ID belonging to you.")


async def history_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Shows recent scan history entries for a watch ID: /history <id>."""
    telegram_id = update.message.from_user.id
    user_id = await asyncio.to_thread(get_or_create_user, telegram_id)

    if not context.args:
        await update.message.reply_text("Usage: /history <ID>")
        return

    try:
        prompt_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("The ID must be a number.")
        return

    entries = await asyncio.to_thread(get_watch_history, user_id, prompt_id, 5)
    if not entries:
        await update.message.reply_text(f"No scan history found for watch #{prompt_id}.")
        return

    msg = f"Scan History for Watch #{prompt_id}:\n\n"
    for item in entries:
        snippet = (item.get("sanitized_text") or "")[:120].replace("\n", " ")
        msg += f"- {item.get('scraped_at')} | Hash: {str(item.get('content_hash'))[:10]}...\n  {snippet}\n\n"

    await _send_chunked(update, msg)


async def pause_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Pauses a specific watch by ID, or all watches if no ID is passed."""
    telegram_id = update.message.from_user.id
    user_id = await asyncio.to_thread(get_or_create_user, telegram_id)

    if context.args:
        try:
            prompt_id = int(context.args[0])
        except ValueError:
            await update.message.reply_text("The ID must be a number.")
            return

        if await asyncio.to_thread(pause_prompt, user_id, prompt_id):
            await update.message.reply_text(f"Watch #{prompt_id} has been paused.")
        else:
            await update.message.reply_text("Could not find a watch with that ID belonging to you.")
        return

    await asyncio.to_thread(pause_all_user_watches, user_id)
    await update.message.reply_text(
        "All active watches have been paused.\n\n"
        "Your daemon will no longer check those URLs. You are free to start a new watch by sending me a new intent!"
    )


async def list_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Shows the user all their watches, IDs, schedule, and next check time."""
    telegram_id = update.message.from_user.id
    user_id = await asyncio.to_thread(get_or_create_user, telegram_id)
    prompts = await asyncio.to_thread(get_user_prompts, user_id)

    if not prompts:
        await update.message.reply_text("You have no watches in the database.")
        return

    msg = "Your Watches:\n\n"
    for p in prompts:
        status = "ACTIVE" if p["is_active"] else "PAUSED"
        win = f"{p.get('active_window_start') or 'Any'} - {p.get('active_window_end') or 'Any'}"
        msg += (
            f"ID: {p['id']} | {status}\n"
            f"Intent: {p['intent']}\n"
            f"URL: {p['target_url']}\n"
            f"Window: {win} | Next: {p.get('next_scrape_at')}\n\n"
        )

    msg += "Commands: /scan <ID>, /pause <ID>, /resume <ID>, /delete <ID>, /schedule <ID> ..."
    await _send_chunked(update, msg)


async def resume_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Resumes a specific watch by ID and wakes the daemon."""
    telegram_id = update.message.from_user.id
    user_id = await asyncio.to_thread(get_or_create_user, telegram_id)

    if not context.args:
        await update.message.reply_text("Please provide the ID. Example: /resume 5\nUse /list to see your IDs.")
        return

    try:
        prompt_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("The ID must be a number.")
        return

    within_limit = await asyncio.to_thread(check_user_limit, user_id)
    if not within_limit:
        await update.message.reply_text("You have reached your active watch limit! Please pause one first.")
        return

    success = await asyncio.to_thread(resume_prompt, user_id, prompt_id)
    if success:
        trigger_daemon_wake()
        await update.message.reply_text(f"Watch #{prompt_id} has been resumed and added to the active queue!")
    else:
        await update.message.reply_text("Could not find a watch with that ID belonging to you.")


async def delete_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Permanently deletes a single watch by ID."""
    telegram_id = update.message.from_user.id
    user_id = await asyncio.to_thread(get_or_create_user, telegram_id)

    if not context.args:
        await update.message.reply_text("Usage: /delete <ID>")
        return

    try:
        prompt_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("The ID must be a number.")
        return

    if await asyncio.to_thread(delete_watch, user_id, prompt_id):
        await update.message.reply_text(f"Watch #{prompt_id} and its history have been deleted.")
    else:
        await update.message.reply_text("Could not find a watch with that ID belonging to you.")


async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Wipes the user's slate clean."""
    telegram_id = update.message.from_user.id
    user_id = await asyncio.to_thread(get_or_create_user, telegram_id)

    await asyncio.to_thread(delete_all_user_watches, user_id)

    await update.message.reply_text("All your watches and history have been permanently deleted.")


async def alerts_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Views or updates opt-in notification channels (telegram, gmail, sms)."""
    telegram_id = update.message.from_user.id
    user_id = await asyncio.to_thread(get_or_create_user, telegram_id)

    if len(context.args) >= 2:
        channel = context.args[0].lower()
        state_str = context.args[1].lower()
        if state_str not in ("on", "off"):
            await update.message.reply_text("State must be 'on' or 'off'. Example: /alerts gmail on user@gmail.com")
            return
        enabled = state_str == "on"

        if channel == "telegram":
            await asyncio.to_thread(update_user_notification_settings, user_id, telegram_enabled=enabled)
        elif channel == "gmail":
            email_val = context.args[2] if len(context.args) >= 3 else None
            await asyncio.to_thread(
                update_user_notification_settings, user_id, email=email_val, email_enabled=enabled
            )
        elif channel == "sms":
            phone_val = context.args[2] if len(context.args) >= 3 else None
            await asyncio.to_thread(
                update_user_notification_settings, user_id, phone_number=phone_val, sms_enabled=enabled
            )
        else:
            await update.message.reply_text("Supported channels: telegram, gmail, sms")
            return

    settings = await asyncio.to_thread(get_user_notification_settings, user_id) or {}
    await update.message.reply_text(
        "Opt-In Alert Channels:\n"
        f"- Telegram: {'ON' if settings.get('telegram_enabled') else 'OFF'}\n"
        f"- Gmail: {'ON' if settings.get('email_enabled') else 'OFF'} ({settings.get('email') or 'not set'})\n"
        f"- SMS: {'ON' if settings.get('sms_enabled') else 'OFF'} ({settings.get('phone_number') or 'not set'})\n\n"
        "Toggle with: /alerts <telegram|gmail|sms> <on|off> [email_or_phone]"
    )


async def issue_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Submits an issue report from Telegram and forwards it to admin channels."""
    telegram_id = update.message.from_user.id
    user_id = await asyncio.to_thread(get_or_create_user, telegram_id)

    if not context.args:
        await update.message.reply_text("Usage: /issue <describe your issue>")
        return

    message_text = " ".join(context.args).strip()
    issue = await asyncio.to_thread(
        create_issue_report, user_id=user_id, category="telegram_report", message=message_text
    )
    await asyncio.to_thread(notify_admin_issue, issue, telegram_id)

    await update.message.reply_text(f"Issue #{issue['id']} logged and sent to the developer.")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Brings up the detailed instruction manual."""
    help_text = (
        "Look Out - Instruction Manual\n\n"
        "How to start a new watch:\n"
        "Send a text message explaining what you want to look for.\n\n"
        "Command Reference:\n"
        "/list - View all your watches, windows, and next scan times.\n"
        "/scan <ID> - Trigger an immediate scan for a watch.\n"
        "/schedule <ID> <START> <END> [TZ] - Update active window.\n"
        "/history <ID> - View recent scan history for a watch.\n"
        "/pause [ID] - Pause one watch by ID, or all watches.\n"
        "/resume <ID> - Reactivate a paused watch.\n"
        "/delete <ID> - Permanently delete one watch.\n"
        "/clear - Permanently wipe all your watches and history.\n"
        "/alerts - View or toggle opt-in Telegram, Gmail, and SMS channels.\n"
        "/issue <text> - Report an issue to the developer.\n"
        "/help - Show this manual."
    )
    await update.message.reply_text(help_text)


def main():
    validate_fn = getattr(config, "validate_production_config", None)
    if callable(validate_fn):
        validate_fn()

    if not config.TELEGRAM_BOT_TOKEN:
        print("Error: Telegram token not found in config.")
        return

    app = Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.TEXT & ~filters.COMMAND, handle_intent)],
        states={
            WAITING_FOR_URL: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_url)]
        },
        fallbacks=[
            CommandHandler("start", start_command),
            CommandHandler("cancel", cancel_command),
        ],
    )

    app.add_handler(conv_handler)
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("cancel", cancel_command))
    app.add_handler(CommandHandler("scan", scan_command))
    app.add_handler(CommandHandler("schedule", schedule_command))
    app.add_handler(CommandHandler("history", history_command))
    app.add_handler(CommandHandler("pause", pause_command))
    app.add_handler(CommandHandler("list", list_command))
    app.add_handler(CommandHandler("resume", resume_command))
    app.add_handler(CommandHandler("delete", delete_command))
    app.add_handler(CommandHandler("clear", clear_command))
    app.add_handler(CommandHandler("alerts", alerts_command))
    app.add_handler(CommandHandler("issue", issue_command))
    app.add_handler(CommandHandler("help", help_command))

    print("--- Look Out Telegram Interface Running ---")
    app.run_polling()


if __name__ == "__main__":
    main()