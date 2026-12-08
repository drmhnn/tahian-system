"""My Work: a tailor sees only the unfinished orders currently assigned to them."""
import uuid

from flask import Blueprint, abort, g, render_template

from db import query_all
from helpers import business_today
from measurements import load_measurement
from production import move_options
from security import roles_required
from views.dashboard import DEADLINE_SORT, add_due_info

bp = Blueprint("tailor_work", __name__)


def my_orders(order_id=None):
    """This tailor's unfinished orders, or just one of them. None when the login is not linked to an active tailor."""
    if g.user["tailor_id"] is None:
        return []
    where, params = "o.tailor_id = %s AND o.stage <> 'claimed'", [g.user["tailor_id"]]
    if order_id is not None:
        where += " AND o.order_id = %s"
        params.append(order_id)
    orders = query_all(
        """SELECT o.order_id, o.garment_type, o.quantity, o.stage, o.tailor_id, o.is_rush, o.due_date, o.design_notes,
                  o.measurement_id, c.full_name AS customer_name
           FROM orders o JOIN customers c ON c.customer_id = o.customer_id
           WHERE """ + where + " ORDER BY (o.stage = 'in_progress') DESC, " + DEADLINE_SORT, params)
    for order in add_due_info(orders, business_today()):
        measurement = load_measurement(order["measurement_id"])
        order["numbers"] = measurement["numbers"] if measurement else []
        order["can_finish"] = move_options(g.user, order)["next"] == "ready"
        order["request_id"] = str(uuid.uuid4())
    return orders


@bp.route("/my-work")
@roles_required("tailor")
def index():
    return render_template("tailor_work.html", orders=my_orders(), single=False)


@bp.route("/my-work/<int:order_id>")
@roles_required("tailor")
def one_order(order_id):
    """Where the job-slip QR code leads a tailor. Opening it changes nothing."""
    orders = my_orders(order_id)
    if not orders:     # another tailor's order, a claimed order or no such order: the same answer for all three
        abort(403, "This order is not assigned to you, or it has already been claimed.")
    return render_template("tailor_work.html", orders=orders, single=True)
