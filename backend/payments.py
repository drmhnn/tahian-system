"""Payments. Balance = total price minus the sum of that order's payment records.
No balance is stored, so it can never become out of date."""
from db import commit, execute, query_one
from helpers import business_today
from rules import payment_kind


def get_balance(order_id):
    """Return total, paid and balance for one order (or None if the order does not exist)."""
    return query_one(
        """SELECT o.total_price AS total, coalesce(sum(p.amount), 0) AS paid,
                  o.total_price - coalesce(sum(p.amount), 0) AS balance, count(p.payment_id) AS payment_count
           FROM orders o LEFT JOIN payments p ON p.order_id = o.order_id
           WHERE o.order_id = %s GROUP BY o.order_id""",
        (order_id,),
    )


def add_payment(order_id, amount, method, user_id):
    """Record one payment. Returns (True, message) or (False, reason).

    The order row is locked first (FOR UPDATE), so two staff members paying at the
    same moment cannot together pay more than the balance."""
    if query_one("SELECT order_id FROM orders WHERE order_id = %s FOR UPDATE", (order_id,)) is None:
        return False, "That order does not exist."

    info = get_balance(order_id)
    if info["balance"] <= 0:
        return False, "This order is already fully paid."
    if amount > info["balance"]:
        return False, "The payment is more than the remaining balance."

    kind = payment_kind(amount, info["balance"], info["payment_count"])
    execute(
        """INSERT INTO payments (order_id, recorded_by, amount, payment_method, payment_kind, payment_date)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (order_id, user_id, amount, method, kind, business_today()),
    )
    commit()
    return True, "Payment recorded."
