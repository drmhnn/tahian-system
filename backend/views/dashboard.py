"""Dashboard: counts and lists calculated from PostgreSQL on every page load."""
from flask import Blueprint, g, redirect, render_template, url_for

from db import query_all, query_one
from helpers import business_today, due_state, home_endpoint_for, late_text
from security import roles_required

bp = Blueprint("dashboard", __name__)

# Each order row also carries what has been paid so far (sum of its payment records).
# Balance = total price - payments. No balance is stored in the database.
ORDER_ROWS_SQL = """
    SELECT o.order_id, o.garment_type, o.stage, o.tailor_id, o.is_rush, o.due_date, o.order_date, o.claimed_date, o.quantity,
           o.total_price, c.full_name AS customer_name, t.full_name AS tailor_name,
           o.total_price - coalesce(p.paid, 0) AS balance
    FROM orders o
    JOIN customers c ON c.customer_id = o.customer_id
    LEFT JOIN tailors t ON t.tailor_id = o.tailor_id
    LEFT JOIN (SELECT order_id, sum(amount) AS paid FROM payments GROUP BY order_id) p
           ON p.order_id = o.order_id
"""


def add_due_info(orders, today):
    """Attach 'due_state' and 'late' text to each order row for the template."""
    for order in orders:
        order["due_state"] = due_state(order["due_date"], today)
        order["late"] = ""
        if order["due_state"] == "overdue":
            order["late"] = late_text(order["due_date"], today)
    return orders


@bp.route("/")
@roles_required("owner", "staff", "tailor")
def index():
    if g.user["role"] == "tailor":  # tailors have their own simple workspace
        return redirect(url_for(home_endpoint_for("tailor")))

    today = business_today()

    counts = query_one(
        """SELECT count(*) FILTER (WHERE stage = 'in_progress') AS in_progress,
                  count(*) FILTER (WHERE stage = 'ready') AS ready,
                  count(*) FILTER (WHERE due_date = %s) AS due_today,
                  count(*) FILTER (WHERE due_date < %s) AS overdue
           FROM orders WHERE stage <> 'claimed'""",
        (today, today),
    )
    counts["active"] = counts["in_progress"] + counts["ready"]

    # Money still to collect on orders that are waiting for pickup.
    to_collect = query_one(
        "SELECT coalesce(sum(balance), 0) AS total FROM (" + ORDER_ROWS_SQL
        + " WHERE o.stage = 'ready') ready_orders WHERE balance > 0"
    )["total"]

    # Same stock rule as the Inventory page: zero = out, at or below minimum = low.
    stock = query_one(
        """SELECT count(*) FILTER (WHERE current_qty = 0) AS out_of_stock,
                  count(*) FILTER (WHERE current_qty > 0 AND current_qty <= min_threshold) AS low
           FROM inventory_items"""
    )

    recent_orders = query_all(
        ORDER_ROWS_SQL + " ORDER BY o.order_date DESC, o.order_id DESC LIMIT 5"
    )
    pickup_orders = query_all(
        ORDER_ROWS_SQL + " WHERE o.stage = 'ready' ORDER BY o.due_date, o.order_id LIMIT 3"
    )

    # Share of active orders still in progress, for the doughnut chart (0-100).
    in_progress_percent = 0
    if counts["active"] > 0:
        in_progress_percent = round(counts["in_progress"] / counts["active"] * 100)

    return render_template(
        "dashboard.html",
        counts=counts,
        to_collect=to_collect,
        stock=stock,
        low_total=stock["low"] + stock["out_of_stock"],
        in_progress_percent=in_progress_percent,
        recent_orders=add_due_info(recent_orders, today),
        pickup_orders=add_due_info(pickup_orders, today),
        today=today,
    )
