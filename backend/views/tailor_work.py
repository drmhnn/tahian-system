"""The Tailor's own workspace: only orders assigned to this tailor."""
from flask import Blueprint, g, render_template

from db import query_all
from helpers import business_today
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
            """SELECT o.order_id, o.garment_type, o.quantity, o.stage, o.is_rush, o.due_date,
                      o.design_notes, c.full_name AS customer_name
               FROM orders o JOIN customers c ON c.customer_id = o.customer_id
               WHERE o.tailor_id = %s AND o.stage <> 'claimed'
               ORDER BY o.is_rush DESC, o.due_date, o.order_id""",
            (g.user["tailor_id"],),
        )
        add_due_info(orders, today)
    return render_template("tailor_work.html", orders=orders, today=today)
