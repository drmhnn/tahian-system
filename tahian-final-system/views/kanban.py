"""Production Kanban: In Progress -> Ready for Pickup -> Claimed. The board only reads orders;
every move is posted to the shared stage endpoint (orders.move)."""
import uuid

from flask import Blueprint, g, render_template, request

from db import query_all, query_one
from helpers import business_today
from production import move_options
from rules import clean_text, parse_id
from security import roles_required
from views.dashboard import DEADLINE_SORT, ORDER_ROWS_SQL, add_due_info

bp = Blueprint("kanban", __name__)

CLAIMED_LIMIT = 40
COLUMNS = [
    {"key": "in_progress", "label": "In Progress", "hint": "Being made by the tailors", "icon": "clock", "tone": "bg-sand text-ochre",
     "sort": DEADLINE_SORT, "next_label": "Mark ready", "next_icon": "package-check",
     "empty_title": "Nothing in progress", "empty_text": "Orders being made will appear here."},
    {"key": "ready", "label": "Ready for Pickup", "hint": "Finished, waiting for the customer", "icon": "package-check",
     "tone": "bg-sage text-moss", "sort": DEADLINE_SORT, "next_label": "Mark claimed", "next_icon": "circle-check-big",
     "empty_title": "Nothing ready yet", "empty_text": "Mark an order ready when the garment is finished."},
    # Claimed: latest claim first; two claims on the same day are ordered by the time in the stage history.
    {"key": "claimed", "label": "Claimed", "hint": "Collected by the customer", "icon": "circle-check-big", "tone": "bg-soft text-accent",
     "sort": """claimed_date DESC NULLS LAST, (SELECT max(changed_at) FROM order_stage_logs l
                WHERE l.order_id = listing.order_id AND l.new_stage = 'claimed') DESC NULLS LAST, order_id DESC LIMIT %d""" % CLAIMED_LIMIT,
     "empty_title": "No claimed orders", "empty_text": "Orders handed to customers will appear here."},
]


@bp.route("/production")
@roles_required("owner", "staff")
def index():
    today = business_today()
    tailor = request.args.get("tailor", "all")
    where, params = "stage = %s", []
    if tailor == "unassigned":
        where += " AND tailor_id IS NULL"
    elif parse_id(tailor) is not None:
        where += " AND tailor_id = %s"
        params.append(parse_id(tailor))
    else:
        tailor = "all"

    columns = []
    for column in COLUMNS:
        source = "FROM (" + ORDER_ROWS_SQL + ") listing WHERE " + where
        orders = add_due_info(query_all("SELECT * " + source + " ORDER BY " + column["sort"], [column["key"]] + params), today)
        total = query_one("SELECT count(*) AS n " + source, [column["key"]] + params)["n"]
        for order in orders:
            order["options"] = move_options(g.user, order)
            order["request_id"] = str(uuid.uuid4())      # lets the server ignore an accidental double submit
        columns.append(dict(column, orders=orders, total=total))

    open_orders = columns[0]["orders"] + columns[1]["orders"]
    return render_template(
        "kanban.html", columns=columns, q=clean_text(request.args.get("q")), tailor=tailor, tailors=query_all(
            "SELECT tailor_id, full_name FROM tailors WHERE is_active ORDER BY full_name"),
        shown=sum(column["total"] for column in columns), everything=query_one("SELECT count(*) AS n FROM orders")["n"],
        overdue=sum(order["due_state"] == "overdue" for order in open_orders),
        due_today=sum(order["due_state"] == "today" for order in open_orders))
