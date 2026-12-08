"""Pickup SMS: one "your order is ready" text when an order first becomes Ready for Pickup.

queue_pickup_sms() writes a 'pending' row INSIDE the stage-change transaction; send_notification() runs AFTER the commit,
so a sending problem can never undo the stage change. Statuses: pending, simulated (nothing sent), accepted (the provider
took it; this does not prove the phone received it), failed, unknown (we cannot tell whether it was sent).
Provider: Semaphore, POST https://api.semaphore.co/api/v4/messages with apikey, number, message and optional sendername."""
import json
import logging
import socket
import urllib.error
import urllib.parse
import urllib.request

from flask import current_app

from db import commit, execute, query_all, query_one, rollback
from payments import get_balance
from rules import clean_mobile, is_mobile

SEMAPHORE_URL = "https://api.semaphore.co/api/v4/messages"
DEMO_NUMBER_PREFIX = "0900"       # every fictional customer and tailor number (database/seed.sql and scripts/seed_demo.py) starts like this
STATUS_LABELS = {"pending": "SMS pending", "simulated": "SMS simulated", "accepted": "SMS accepted by provider",
                 "failed": "SMS failed", "unknown": "SMS result unknown"}
logger = logging.getLogger("tahian.sms")


def normalize_mobile(text):
    """'+63 917 123 4567', '639171234567' or '09171234567' -> '09171234567', or None for anything else."""
    digits = clean_mobile(text)
    if digits.startswith("+63"):
        digits = "0" + digits[3:]
    elif digits.startswith("63") and len(digits) == 12:
        digits = "0" + digits[2:]
    return digits if is_mobile(digits) else None


def build_message(order_id):
    """Returns (text, recipient). The recipient is None when the customer has no usable mobile number."""
    order = query_one("""SELECT o.order_id, c.full_name, c.mobile_number FROM orders o
                         JOIN customers c ON c.customer_id = o.customer_id WHERE o.order_id = %s""", (order_id,))
    balance = get_balance(order_id)["balance"]
    text = "%s: Hi %s, your order ORD %d is ready for pickup. " % (current_app.config["SMS_SHOP_NAME"], order["full_name"], order_id)
    text += "Balance due: PHP {:,.2f}.".format(balance) if balance > 0 else "It is fully paid."
    return text, normalize_mobile(order["mobile_number"])


def queue_pickup_sms(order_id, stage_log_id):
    """Write the first attempt for this Ready event (no send, no commit). An order is texted automatically at most once:
    if it already has any notification, moving it back and to Ready again adds nothing (staff can use Retry)."""
    if latest_notification(order_id):
        return None
    return insert_attempt(stage_log_id, 1, order_id)


def insert_attempt(stage_log_id, attempt_number, order_id):
    """A 'pending' row when the customer has a usable number, otherwise a 'failed' one (there is nothing to send)."""
    text, recipient = build_message(order_id)
    row = execute(
        """INSERT INTO notification_logs (stage_log_id, attempt_number, status, recipient, message_text, error_message)
           VALUES (%s, %s, %s, %s, %s, %s) RETURNING notification_id""",
        (stage_log_id, attempt_number, "pending" if recipient else "failed", recipient, text,
         None if recipient else "The customer has no valid mobile number.")).fetchone()
    return row["notification_id"]


def send_notification(notification_id):
    """Send one 'pending' row and save the result. Never raises: the stage change is already saved."""
    try:
        row = query_one("SELECT recipient, message_text FROM notification_logs WHERE notification_id = %s AND status = 'pending'",
                        (notification_id,))
        if row is None:
            return
        result = deliver(row["recipient"], row["message_text"])
    except Exception:
        logger.exception("Unexpected error while sending SMS %s", notification_id)
        rollback()
        result = {"status": "unknown", "error": "Unexpected error while sending. Check the server log."}
    try:
        execute("""UPDATE notification_logs SET status = %s, provider_message_id = %s, error_message = %s, retryable = %s,
                   updated_at = now() WHERE notification_id = %s""",
                (result["status"], result.get("provider_message_id"), result.get("error"), result.get("retryable", False), notification_id))
        commit()
    except Exception:
        logger.exception("Could not save the result of SMS %s", notification_id)
        rollback()


def deliver(recipient, text):
    """Simulation, or the real provider. Returns {'status', 'provider_message_id', 'error', 'retryable'}."""
    config = current_app.config
    if config["SMS_MODE"] != "live":
        return {"status": "simulated"}
    if recipient.startswith(DEMO_NUMBER_PREFIX):
        return {"status": "failed", "error": "Live mode: numbers starting with 0900 are the fictional demonstration numbers, so nothing was sent."}
    if config["SMS_ALLOWED_RECIPIENTS"] and recipient not in config["SMS_ALLOWED_RECIPIENTS"]:
        return {"status": "failed", "error": "Live mode: this number is not in SMS_ALLOWED_RECIPIENTS, so nothing was sent."}
    if not config["SEMAPHORE_API_KEY"]:
        return {"status": "failed", "error": "Live mode is on but SEMAPHORE_API_KEY is empty."}
    return send_with_semaphore(recipient, text)


def send_with_semaphore(recipient, text):
    """One POST to Semaphore. Safe to retry: the provider was never reached, or HTTP 429. Not retried: any other HTTP 4xx.
    'unknown' (the text may or may not have gone out): timeouts, HTTP 5xx, an answer we cannot read."""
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
    except OSError as problem:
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


def latest_notification(order_id):
    """The newest attempt for this order, or None. 'shown' is the status to display: a row still 'pending' after
    5 minutes means the app stopped before it saw the answer, so it is shown as 'unknown'."""
    row = query_one(
        """SELECT n.*, CASE WHEN n.status = 'pending' AND n.updated_at < now() - interval '5 minutes' THEN 'unknown'
                            ELSE n.status END AS shown
           FROM notification_logs n JOIN order_stage_logs l ON l.log_id = n.stage_log_id
           WHERE l.order_id = %s ORDER BY n.notification_id DESC LIMIT 1""", (order_id,))
    if row:
        row["label"] = STATUS_LABELS[row["shown"]]
        row["can_retry"] = row["shown"] in ("failed", "unknown")
    return row


def retry(order_id, previous):
    """Add the next attempt for the same Ready event, commit, then send it. A stale 'pending' row is closed as 'unknown' first."""
    if previous["status"] == "pending":
        execute("""UPDATE notification_logs SET status = 'unknown', error_message = 'The app stopped before the result was saved.',
                   updated_at = now() WHERE notification_id = %s""", (previous["notification_id"],))
    notification_id = insert_attempt(previous["stage_log_id"], previous["attempt_number"] + 1, order_id)
    commit()
    send_notification(notification_id)


def retry_notification(order_id):
    """The Retry SMS button. Returns (ok, message). The order row is locked, so two quick clicks send one text."""
    query_one("SELECT order_id FROM orders WHERE order_id = %s FOR UPDATE", (order_id,))
    row = latest_notification(order_id)
    if row is None or not row["can_retry"]:
        rollback()
        return False, "There is no failed or unknown pickup SMS to retry for this order."
    retry(order_id, row)
    return True, "Retry sent. See the SMS status below."


def retry_safe_failures():
    """For scripts/retry_sms.py. Retries only failures marked retryable, up to SMS_MAX_ATTEMPTS attempts per order.
    'unknown' results and permanent failures are never retried automatically. Returns how many were retried."""
    orders = query_all("SELECT DISTINCT l.order_id FROM notification_logs n JOIN order_stage_logs l ON l.log_id = n.stage_log_id")
    sent = 0
    for order in orders:
        query_one("SELECT order_id FROM orders WHERE order_id = %s FOR UPDATE", (order["order_id"],))
        row = latest_notification(order["order_id"])
        if row["status"] == "failed" and row["retryable"] and row["recipient"] and row["attempt_number"] < current_app.config["SMS_MAX_ATTEMPTS"]:
            retry(order["order_id"], row)
            sent += 1
        else:
            rollback()
    return sent
