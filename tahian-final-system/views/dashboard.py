"""Dashboard: counts and short lists, calculated from PostgreSQL on every visit."""
from flask import Blueprint, g, redirect, render_template, url_for

from db import query_all, query_one
from helpers import business_today, due_state, late_text
from security import ALL_ROLES, roles_required

bp = Blueprint("dashboard", __name__)

# One row per order with its customer, tailor and balance (total price minus its payments). Orders, Kanban and Dashboard use it.
ORDER_ROWS_SQL = """
    SELECT o.order_id, o.garment_type, o.stage, o.tailor_id, o.is_rush, o.due_date, o.order_date, o.claimed_date, o.quantity,
           o.total_price, c.full_name AS customer_name, t.full_name AS tailor_name, o.total_price - coalesce(p.paid, 0) AS balance,
           -- "New" for 24 hours after the order was created (the first stage-history row, written in the same transaction as the
           -- order), measured with the database clock, never DEMO_DATE. Claimed orders are never new.
           o.stage <> 'claimed' AND EXISTS (SELECT 1 FROM order_stage_logs l WHERE l.order_id = o.order_id AND l.previous_stage IS NULL
                                            AND l.changed_at > now() - interval '24 hours') AS is_new
    FROM orders o
    JOIN customers c ON c.customer_id = o.customer_id
    LEFT JOIN tailors t ON t.tailor_id = o.tailor_id
    LEFT JOIN (SELECT order_id, sum(amount) AS paid FROM payments GROUP BY order_id) p ON p.order_id = o.order_id"""

# Business rule: open orders are ordered by the promised date first. A Rush order only wins when the dates are the same, then the
# older order, then the order number (so the order is always the same). Orders without a due date go last. Used by Orders
# (Most urgent), both open Kanban columns, My Work and the Dashboard pickup list.
DEADLINE_SORT = "due_date NULLS LAST, is_rush DESC, order_date, order_id"


def add_due_info(orders, today):
    """Adds 'due_state' (overdue / today / upcoming) and the 'late' text ('3 days late') to each order."""
    for order in orders:
        order["due_state"] = due_state(order["due_date"], today)
        order["late"] = late_text(order["due_date"], today) if order["due_state"] == "overdue" else ""
    return orders


@bp.route("/")
@roles_required(*ALL_ROLES)
def index():
    if g.user["role"] == "tailor":
        return redirect(url_for("tailor_work.index"))
    today = business_today()
    counts = query_one(
        """SELECT count(*) FILTER (WHERE stage = 'in_progress') AS in_progress, count(*) FILTER (WHERE stage = 'ready') AS ready,
                  count(*) FILTER (WHERE due_date = %s) AS due_today, count(*) FILTER (WHERE due_date < %s) AS overdue
           FROM orders WHERE stage <> 'claimed'""", (today, today))
    counts["active"] = counts["in_progress"] + counts["ready"]
    stock = query_one("""SELECT count(*) FILTER (WHERE current_qty = 0) AS out_of_stock,
                                count(*) FILTER (WHERE current_qty > 0 AND current_qty <= min_threshold) AS low
                         FROM inventory_items""")
    pickup_orders = query_all(ORDER_ROWS_SQL + " WHERE o.stage = 'ready' ORDER BY " + DEADLINE_SORT)
    return render_template(
        "dashboard.html", counts=counts, stock=stock, today=today,
        to_collect=sum(o["balance"] for o in pickup_orders if o["balance"] > 0),
        in_progress_percent=round(counts["in_progress"] / counts["active"] * 100) if counts["active"] else 0,
        recent_orders=add_due_info(query_all(ORDER_ROWS_SQL + " ORDER BY o.order_date DESC, o.order_id DESC LIMIT 5"), today),
        pickup_orders=add_due_info(pickup_orders[:3], today))
