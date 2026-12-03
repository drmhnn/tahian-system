"""Pickup SMS: "your order is ready" text, sent once when an order first becomes Ready for Pickup.

How it fits together (full explanation in docs/SMS.md):
  1. production.change_stage() calls queue_pickup_sms() INSIDE the same transaction as the stage change. It writes one
     'pending' row to notification_logs (or nothing, if this order was already notified).
  2. After the stage change is committed, change_stage() calls send_notification(). A failure here never undoes the stage change.
  3. Statuses: pending (not sent yet) / simulated (test mode, nothing sent) / accepted (the provider took the message;
     this is NOT proof that the phone received it) / failed (rejected, safe to try again or not, see 'retryable') /
     unknown (we cannot tell whether it was sent: never retried automatically). 'delivered' is never set, because the
     provider's documentation only shows network-level status, not delivery to the handset.

The provider is Semaphore (https://api.semaphore.co/docs). Only what that page documents is used:
POST https://api.semaphore.co/api/v4/messages with the fields apikey, number, message and (optionally) sendername."""
import json
import logging
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta

from flask import current_app

from db import commit, execute, query_all, query_one, rollback
from payments import get_balance

SEMAPHORE_URL = "https://api.semaphore.co/api/v4/messages"
PENDING_STALE_MINUTES = 5   # a 'pending' row older than this means the app stopped before it knew the result

logger = logging.getLogger("tahian.sms")

STATUS_LABELS = {
    "pending": "SMS pending",
    "simulated": "SMS simulated (nothing was sent)",
    "accepted": "SMS accepted by provider",
    "failed": "SMS failed",
    "unknown": "SMS result unknown",
    "delivered": "SMS delivered",
}


# ---------------------------------------------------------------- the message

def normalize_mobile(text):
    """'+63 917 123 4567', '639171234567' or '09171234567' -> '09171234567'. Returns None when it is not a Philippine mobile number."""
    digits = re.sub(r"[\s\-()]", "", text or "")
    if digits.startswith("+63"):
        digits = "0" + digits[3:]
    elif digits.startswith("63") and len(digits) == 12:
        digits = "0" + digits[2:]
    return digits if re.fullmatch(r"09\d{9}", digits) else None


def build_message(order_id):
    """Returns (text, recipient). recipient is None when the customer has no usable mobile number."""
    order = query_one(
        """SELECT o.order_id, c.full_name, c.mobile_number FROM orders o
           JOIN customers c ON c.customer_id = o.customer_id WHERE o.order_id = %s""", (order_id,))
    balance = get_balance(order_id)["balance"]
    text = "%s: Hi %s, your order ORD %d is ready for pickup. " % (current_app.config["SMS_SHOP_NAME"], order["full_name"], order["order_id"])
    text += "Balance due: PHP {:,.2f}.".format(balance) if balance > 0 else "It is fully paid."
    return text, normalize_mobile(order["mobile_number"])


# ---------------------------------------------------------------- step 1: record it (inside the stage-change transaction)

def queue_pickup_sms(order_id, stage_log_id):
    """Write the first 'pending' row for this Ready event. Does NOT send and does NOT commit.
    Rule: an order is texted at most once automatically. If it already has any notification (even a failed or simulated one),
    moving it back and then to Ready again does nothing; use Retry on Order Details if staff really want another text."""
    if query_one(
        """SELECT 1 AS found FROM notification_logs n JOIN order_stage_logs l ON l.log_id = n.stage_log_id
           WHERE l.order_id = %s LIMIT 1""", (order_id,)):
        return None
    text, recipient = build_message(order_id)
    if recipient is None:
        execute(
            """INSERT INTO notification_logs (stage_log_id, status, recipient, message_text, error_message)
               VALUES (%s, 'failed', NULL, %s, 'The customer has no valid mobile number.')""", (stage_log_id, text))
        return None
    row = execute(
        """INSERT INTO notification_logs (stage_log_id, status, recipient, message_text) VALUES (%s, 'pending', %s, %s)
           RETURNING notification_id""", (stage_log_id, recipient, text)).fetchone()
    return row["notification_id"]


# ---------------------------------------------------------------- step 2: send it (after the commit)

def send_notification(notification_id):
    """Send one 'pending' row and save the result. Never raises: the stage change has already been saved."""
    try:
        row = query_one("SELECT recipient, message_text FROM notification_logs WHERE notification_id = %s AND status = 'pending'", (notification_id,))
        if row is None:
            return
        result = deliver(row["recipient"], row["message_text"])
    except Exception:  # anything unexpected: we cannot know whether a text went out
        logger.exception("Unexpected error while sending SMS %s", notification_id)
        rollback()
        result = {"status": "unknown", "error": "Unexpected error while sending. Check the server log.", "retryable": False}
    try:
        execute(
            """UPDATE notification_logs SET status = %s, provider_message_id = %s, error_message = %s, retryable = %s, updated_at = now()
               WHERE notification_id = %s""",
            (result["status"], result.get("provider_message_id"), result.get("error"), result.get("retryable", False), notification_id))
        commit()
    except Exception:
        logger.exception("Could not save the result of SMS %s", notification_id)
        rollback()


def deliver(recipient, text):
    """Simulation or the real provider. Returns {'status', 'provider_message_id', 'error', 'retryable'}."""
    config = current_app.config
    if config["SMS_MODE"] != "live":
        return {"status": "simulated"}   # nothing leaves this computer
    if config["SMS_ALLOWED_RECIPIENTS"] and recipient not in config["SMS_ALLOWED_RECIPIENTS"]:
        return {"status": "failed", "error": "Live mode: this number is not in SMS_ALLOWED_RECIPIENTS, so nothing was sent."}
    if not config["SEMAPHORE_API_KEY"]:
        return {"status": "failed", "error": "Live mode is on but SEMAPHORE_API_KEY is empty."}
    return send_with_semaphore(recipient, text)


def send_with_semaphore(recipient, text):
    """One POST to Semaphore. Which outcomes are safe to retry:
    - never reached the provider (connection refused, name not found) or HTTP 429 (too many requests): failed, retryable
    - any other HTTP 4xx (for example a rejected number or key): failed, not retryable
    - timeouts, HTTP 5xx, an answer we cannot read: 'unknown' (the text may or may not have been sent), never retried automatically"""
    config = current_app.config
    fields = {"apikey": config["SEMAPHORE_API_KEY"], "number": recipient, "message": text}
    if config["SEMAPHORE_SENDER_NAME"]:
        fields["sendername"] = config["SEMAPHORE_SENDER_NAME"]
    request = urllib.request.Request(SEMAPHORE_URL, data=urllib.parse.urlencode(fields).encode("utf-8"), method="POST")
    try:
        with urllib.request.urlopen(request, timeout=config["SMS_TIMEOUT_SECONDS"]) as response:
            code, body = response.status, response.read()
    except urllib.error.HTTPError as problem:
        code, body = problem.code, problem.read()
    except urllib.error.URLError as problem:
        if isinstance(problem.reason, (ConnectionRefusedError, socket.gaierror)):
            return {"status": "failed", "error": "Could not reach the SMS provider (%s)." % problem.reason, "retryable": True}
        return {"status": "unknown", "error": "No clear answer from the SMS provider (%s). The text may have been sent." % problem.reason}
    except OSError as problem:  # timeouts and dropped connections
        return {"status": "unknown", "error": "No clear answer from the SMS provider (%s). The text may have been sent." % problem}

    snippet = body.decode("utf-8", "replace")[:200].replace(config["SEMAPHORE_API_KEY"], "***")
    if code == 429:
        return {"status": "failed", "error": "The provider said too many requests (HTTP 429).", "retryable": True}
    if 400 <= code < 500:
        return {"status": "failed", "error": "The provider rejected the request (HTTP %d): %s" % (code, snippet)}
    if not 200 <= code < 300:
        return {"status": "unknown", "error": "The provider answered HTTP %d: %s. The text may have been sent." % (code, snippet)}
    try:
        data = json.loads(body)
        first = data[0] if isinstance(data, list) else data
        message_id = str(first["message_id"])
        provider_status = str(first.get("status", "")).lower()
    except (ValueError, KeyError, IndexError, TypeError):
        return {"status": "unknown", "error": "The provider answered HTTP %d but with no message id: %s" % (code, snippet)}
    if provider_status in ("failed", "refunded"):
        return {"status": "failed", "provider_message_id": message_id, "error": "The provider reports status %s." % provider_status}
    return {"status": "accepted", "provider_message_id": message_id}


# ---------------------------------------------------------------- status, retry

def latest_notification(order_id):
    """The newest attempt for this order, or None. Attempts are never overwritten; each retry adds a row."""
    return query_one(
        """SELECT n.* FROM notification_logs n JOIN order_stage_logs l ON l.log_id = n.stage_log_id
           WHERE l.order_id = %s ORDER BY n.notification_id DESC LIMIT 1""", (order_id,))


def effective_status(row):
    """'pending' for longer than PENDING_STALE_MINUTES really means 'unknown' (the app stopped before it saw the answer)."""
    if row["status"] == "pending" and row["updated_at"] < now_db() - timedelta(minutes=PENDING_STALE_MINUTES):
        return "unknown"
    return row["status"]


def now_db():
    """The database's current time (the same clock that wrote updated_at)."""
    return query_one("SELECT now() AS now")["now"]


def can_retry(row):
    return row is not None and effective_status(row) in ("failed", "unknown")


def retry_notification(order_id):
    """Staff pressed Retry. Adds a new attempt (a fresh message with today's balance) and sends it. Returns (ok, message)."""
    query_one("SELECT order_id FROM orders WHERE order_id = %s FOR UPDATE", (order_id,))   # two clicks at once are handled one after the other
    row = latest_notification(order_id)
    if row is None or not can_retry(row):
        rollback()
        return False, "There is no failed or unknown pickup SMS to retry for this order."
    notification_id = add_attempt(row, order_id)
    commit()
    send_notification(notification_id)
    return True, "Retry sent. See the SMS status below."


def add_attempt(previous, order_id):
    """Insert the next 'pending' attempt for the same Ready event. A stale 'pending' row is first closed as 'unknown'."""
    if previous["status"] == "pending":
        execute("UPDATE notification_logs SET status = 'unknown', error_message = 'The app stopped before the result was saved.', updated_at = now() WHERE notification_id = %s",
                (previous["notification_id"],))
    text, recipient = build_message(order_id)
    if recipient is None:
        return execute(
            """INSERT INTO notification_logs (stage_log_id, attempt_number, status, recipient, message_text, error_message)
               VALUES (%s, %s, 'failed', NULL, %s, 'The customer has no valid mobile number.') RETURNING notification_id""",
            (previous["stage_log_id"], previous["attempt_number"] + 1, text)).fetchone()["notification_id"]
    return execute(
        """INSERT INTO notification_logs (stage_log_id, attempt_number, status, recipient, message_text)
           VALUES (%s, %s, 'pending', %s, %s) RETURNING notification_id""",
        (previous["stage_log_id"], previous["attempt_number"] + 1, recipient, text)).fetchone()["notification_id"]


def retry_safe_failures():
    """For scripts/retry_sms.py (run it every few minutes, see docs/SMS.md). Retries ONLY failures marked retryable that have
    fewer than SMS_MAX_ATTEMPTS attempts. Uncertain ('unknown') and permanent failures are left alone. Returns how many were retried."""
    limit = current_app.config["SMS_MAX_ATTEMPTS"]
    waiting = query_all(
        """SELECT DISTINCT ON (l.order_id) l.order_id, n.* FROM notification_logs n JOIN order_stage_logs l ON l.log_id = n.stage_log_id
           ORDER BY l.order_id, n.notification_id DESC""")
    sent = 0
    for row in waiting:
        if row["status"] == "failed" and row["retryable"] and row["attempt_number"] < limit and row["recipient"]:
            query_one("SELECT order_id FROM orders WHERE order_id = %s FOR UPDATE", (row["order_id"],))
            latest = latest_notification(row["order_id"])
            if latest["notification_id"] != row["notification_id"]:  # somebody retried it in the meantime
                rollback()
                continue
            notification_id = add_attempt(latest, row["order_id"])
            commit()
            send_notification(notification_id)
            sent += 1
    return sent
