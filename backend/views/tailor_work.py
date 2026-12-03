"""The Tailor's own workspace: only orders assigned to this tailor."""
import uuid

from flask import Blueprint, g, render_template

from db import query_all, query_one
from helpers import business_today
from measurements import record_values
from production import move_options
from security import roles_required
from views.dashboard import add_due_info

bp = Blueprint("tailor_work", __name__)


@bp.route("/my-work")
@roles_required("tailor")
def index():
    today = business_today()
    orders = []
    # g.user["tailor_id"] is None when the account has no active tailor roster entry.
    if g.user["tailor_id"] is not None:
        orders = query_all(
            """SELECT o.order_id, o.garment_type, o.quantity, o.stage, o.tailor_id, o.is_rush, o.due_date,
                      o.design_notes, o.measurement_id, c.full_name AS customer_name
               FROM orders o JOIN customers c ON c.customer_id = o.customer_id
               WHERE o.tailor_id = %s AND o.stage <> 'claimed'
               ORDER BY (o.stage = 'in_progress') DESC, o.is_rush DESC, o.due_date NULLS LAST, o.order_id""",
            (g.user["tailor_id"],),
        )
        add_due_info(orders, today)
        for order in orders:
            order["numbers"] = []
            if order["measurement_id"]:
                record = query_one("SELECT * FROM measurement_records WHERE measurement_id = %s", (order["measurement_id"],))
                order["numbers"] = record_values(record)
            order["can_finish"] = move_options(g.user, order)["next"] == "ready"   # the same rule the server enforces on the click
            order["request_id"] = str(uuid.uuid4())
    return render_template("tailor_work.html", orders=orders, today=today)
