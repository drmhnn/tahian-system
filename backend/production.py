"""Production stages. EVERY stage change in the system goes through change_stage(),
so the rules and the stage history are the same on the Kanban board, the order
page and the tailor's workspace."""
from db import commit, execute, query_one
from helpers import business_today
from payments import get_balance
from sms import queue_pickup_sms, send_notification

STAGES = ["in_progress", "ready", "claimed"]


def neighbours(stage):
    """The stage before and after this one: (None, 'ready') for 'in_progress'."""
    position = STAGES.index(stage)
    back = STAGES[position - 1] if position > 0 else None
    forward = STAGES[position + 1] if position < len(STAGES) - 1 else None
    return back, forward


def user_may_move(user, order, new_stage):
    """Who may move which order to which stage.
    - Owner: any one-step move.
    - Staff: any one-step move, except taking a claimed order back.
    - Tailor: only their OWN assigned order, and only In Progress -> Ready for Pickup (never back, never claim)."""
    old_stage = order["stage"]
    if user["role"] == "owner":
        return True
    if user["role"] == "staff":
        return old_stage != "claimed"
    if user["role"] == "tailor":
        own_order = user["tailor_id"] is not None and order["tailor_id"] == user["tailor_id"]
        return own_order and old_stage == "in_progress" and new_stage == "ready"
    return False


def move_options(user, order):
    """The buttons to show for an order: {'back': stage or None, 'next': stage or None}."""
    back, forward = neighbours(order["stage"])
    return {
        "back": back if back and user_may_move(user, order, back) else None,
        "next": forward if forward and user_may_move(user, order, forward) else None,
    }


def change_stage(order_id, new_stage, user, expected_stage, confirm_unpaid=False, request_id=None):
    """Move an order one step. Returns (result, message). Result is one of:
    ok, confirm (unpaid balance: ask first), duplicate, denied, stale, invalid, missing."""
    if new_stage not in STAGES:
        return "invalid", "Unknown stage."

    # Lock the order row, so two people changing it at once are handled one after the other.
    order = query_one(
        "SELECT order_id, tailor_id, stage, order_date FROM orders WHERE order_id = %s FOR UPDATE", (order_id,)
    )
    if order is None:
        return "missing", "That order does not exist."

    # The same phone/browser request sent twice (a retry) must not be applied twice.
    if request_id and query_one("SELECT log_id FROM order_stage_logs WHERE request_id = %s::uuid", (request_id,)):
        return "duplicate", "That update was already saved."

    if order["stage"] != expected_stage:  # somebody else changed it after this page was loaded
        return "stale", "This order was changed by someone else. The page has been refreshed."
    if new_stage not in neighbours(order["stage"]):
        return "invalid", "Move an order one stage at a time."
    if not user_may_move(user, order, new_stage):
        return "denied", "You are not allowed to make that change."

    # Handing over an order with money still owed needs an explicit confirmation (US-09).
    if new_stage == "claimed" and not confirm_unpaid:
        balance = get_balance(order_id)["balance"]
        if balance > 0:
            return "confirm", "This order still has an unpaid balance."

    claimed_date = business_today() if new_stage == "claimed" else None
    execute("UPDATE orders SET stage = %s, claimed_date = %s WHERE order_id = %s", (new_stage, claimed_date, order_id))
    log = execute(
        """INSERT INTO order_stage_logs (order_id, user_id, previous_stage, new_stage, request_id)
           VALUES (%s, %s, %s, %s, %s::uuid) RETURNING log_id""",
        (order_id, user["user_id"], order["stage"], new_stage, request_id or None),
    ).fetchone()

    # First time In Progress -> Ready: record the pickup SMS in the SAME transaction (so a rolled-back move leaves no SMS record) ...
    notification_id = queue_pickup_sms(order_id, log["log_id"]) if (order["stage"], new_stage) == ("in_progress", "ready") else None
    commit()
    # ... and send it only AFTER the commit. Whatever happens while sending, the order has already moved.
    if notification_id:
        send_notification(notification_id)
    return "ok", "Order moved."
