"""Payments. Balance = total price minus the sum of the order's payments. It is never stored, so it cannot go out of date."""
from db import execute, query_one
from helpers import business_today


def get_balance(order_id):
    """{'total', 'paid', 'balance', 'payment_count'} for one order."""
    return query_one(
        """SELECT o.total_price AS total, coalesce(sum(p.amount), 0) AS paid,
                  o.total_price - coalesce(sum(p.amount), 0) AS balance, count(p.payment_id) AS payment_count
           FROM orders o LEFT JOIN payments p ON p.order_id = o.order_id
           WHERE o.order_id = %s GROUP BY o.order_id""", (order_id,))


def add_payment(order_id, amount, method, user_id):
    """Record one payment and return an error message, or None when it was added. The caller commits.
    The order row is locked first, so two people paying at the same moment cannot pay more than the balance."""
    query_one("SELECT order_id FROM orders WHERE order_id = %s FOR UPDATE", (order_id,))
    money = get_balance(order_id)
    if money["balance"] <= 0:
        return "This order is already fully paid."
    if amount > money["balance"]:
        return "The payment is more than the remaining balance."
    # The kind is worked out, not chosen: settles the balance = full, first payment = down payment, otherwise partial.
    if amount == money["balance"]:
        kind = "full"
    elif money["payment_count"] == 0:
        kind = "down_payment"
    else:
        kind = "partial"
    execute("""INSERT INTO payments (order_id, recorded_by, amount, payment_method, payment_kind, payment_date)
               VALUES (%s, %s, %s, %s, %s, %s)""", (order_id, user_id, amount, method, kind, business_today()))
    return None
