"""Production stages. EVERY stage change goes through change_stage(): Kanban, Order Details, My Work and the QR page."""
from db import commit, execute, query_one
from helpers import business_today
from payments import get_balance
from sms import queue_pickup_sms, send_notification

STAGES = ["in_progress", "ready", "claimed"]


def neighbours(stage):
    """(previous stage, next stage), for example (None, 'ready') for 'in_progress'."""
    position = STAGES.index(stage)
    back = STAGES[position - 1] if position > 0 else None
    forward = STAGES[position + 1] if position < len(STAGES) - 1 else None
    return back, forward


def user_may_move(user, order, new_stage):
    """Owner: any one-step move. Staff: any one-step move except taking back a claimed order.
    Tailor: only their own assigned order, and only In Progress -> Ready for Pickup."""
    if user["role"] == "owner":
        return True
    if user["role"] == "staff":
        return order["stage"] != "claimed"
    own_order = user["tailor_id"] is not None and order["tailor_id"] == user["tailor_id"]
    return own_order and order["stage"] == "in_progress" and new_stage == "ready"


def move_options(user, order):
    back, forward = neighbours(order["stage"])
    return {"back": back if back and user_may_move(user, order, back) else None,
            "next": forward if forward and user_may_move(user, order, forward) else None}


def change_stage(order_id, new_stage, user, expected_stage, confirm_unpaid=False, request_id=None):
    """Move an order one step. Returns (result, message); result is ok, confirm, duplicate, denied, stale, invalid or missing."""
    if new_stage not in STAGES:
        return "invalid", "Unknown stage."
    # Lock the order row: two people changing it at the same moment are handled one after the other.
    order = query_one("SELECT order_id, tailor_id, stage FROM orders WHERE order_id = %s FOR UPDATE", (order_id,))
    if order is None:
        return "missing", "That order does not exist."
    # The same request sent twice (double click, phone retry) is applied only once.
    if request_id and query_one("SELECT log_id FROM order_stage_logs WHERE request_id = %s::uuid", (request_id,)):
        return "duplicate", "That update was already saved."
    if order["stage"] != expected_stage:
        return "stale", "This order was changed by someone else. The page has been refreshed."
    if new_stage not in neighbours(order["stage"]):
        return "invalid", "Move an order one stage at a time."
    if not user_may_move(user, order, new_stage):
        return "denied", "You are not allowed to make that change."
    if new_stage == "claimed" and not confirm_unpaid and get_balance(order_id)["balance"] > 0:
        return "confirm", "This order still has an unpaid balance."

    claimed_date = business_today() if new_stage == "claimed" else None
    execute("UPDATE orders SET stage = %s, claimed_date = %s WHERE order_id = %s", (new_stage, claimed_date, order_id))
    log = execute("""INSERT INTO order_stage_logs (order_id, user_id, previous_stage, new_stage, request_id)
                     VALUES (%s, %s, %s, %s, %s::uuid) RETURNING log_id""",
                  (order_id, user["user_id"], order["stage"], new_stage, request_id or None)).fetchone()
    # The SMS record is written in the same transaction (a rolled-back move leaves none) and sent only after the commit.
    notification_id = None
    if order["stage"] == "in_progress" and new_stage == "ready":
        notification_id = queue_pickup_sms(order_id, log["log_id"])
    commit()
    if notification_id:
        send_notification(notification_id)
    return "ok", "Order moved."
