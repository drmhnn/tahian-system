"""Production Kanban: three columns, In Progress -> Ready for Pickup -> Claimed.
The board only READS orders. Every move is sent to the shared stage endpoint (orders.move)."""
import uuid

from flask import Blueprint, g, render_template, request

from db import query_all
from helpers import business_today
from production import move_options
from rules import clean_text, like_pattern
from security import roles_required
from views.dashboard import ORDER_ROWS_SQL, add_due_info

bp = Blueprint("kanban", __name__)

CLAIMED_LIMIT = 40   # the Claimed column shows the most recent claims only

# How each column is sorted (written as SQL so PostgreSQL does the work):
#  In Progress : Rush first, then overdue, then the earliest promised date, orders with no date last.
#  Ready       : earliest promised date first, no date last.
#  Claimed     : most recently claimed first (order number breaks ties, so the order is always the same).
SORTS = {
    "in_progress": "is_rush DESC, (due_date < %s) DESC NULLS LAST, due_date NULLS LAST, order_id",
    "ready": "due_date NULLS LAST, order_id",
    "claimed": "claimed_date DESC NULLS LAST, order_id DESC",
}
COLUMNS = [
    {"key": "in_progress", "label": "In Progress", "hint": "Being made by the tailors", "icon": "clock", "tone": "bg-sand text-ochre",
     "next": "ready", "next_label": "Mark ready", "next_icon": "package-check",
     "empty_title": "Nothing in progress", "empty_text": "Orders being made will appear here."},
    {"key": "ready", "label": "Ready for Pickup", "hint": "Finished, waiting for the customer", "icon": "package-check", "tone": "bg-sage text-moss",
     "next": "claimed", "next_label": "Mark claimed", "next_icon": "circle-check-big",
     "empty_title": "Nothing ready yet", "empty_text": "Mark an order ready when the garment is finished."},
    {"key": "claimed", "label": "Claimed", "hint": "Collected by the customer", "icon": "circle-check-big", "tone": "bg-soft text-accent",
     "next": None, "next_label": "", "next_icon": "",
     "empty_title": "No claimed orders", "empty_text": "Orders handed to customers will appear here."},
]


@bp.route("/production")
@roles_required("owner", "staff")
def index():
    today = business_today()
    q = clean_text(request.args.get("q"))
    tailor = request.args.get("tailor", "all")

    # Each filter adds a condition (with %s placeholders) and its values; the values are never glued into the SQL text.
    where, params = ["true"], []
    if tailor == "unassigned":
        where.append("tailor_id IS NULL")
    elif tailor.isdigit() and int(tailor) < 2_000_000_000:
        where.append("tailor_id = %s")
        params.append(int(tailor))
    else:
        tailor = "all"
    if q:
        text = q[3:].strip() if q.lower().startswith("ord") else q
        like = like_pattern(q)
        if text.isdigit() and int(text) < 2_000_000_000:
            where.append("(order_id = %s OR lower(customer_name) LIKE %s)")
            params += [int(text), like]
        else:
            where.append("lower(customer_name) LIKE %s")
            params.append(like)

    columns, shown, overdue, due_today = [], 0, 0, 0
    for column in COLUMNS:
        key = column["key"]
        base = "FROM (" + ORDER_ROWS_SQL + ") listing WHERE stage = %s AND " + " AND ".join(where)
        sort_values = [today] if key == "in_progress" else []
        limit = " LIMIT %d" % CLAIMED_LIMIT if key == "claimed" else ""
        orders = query_all("SELECT * " + base + " ORDER BY " + SORTS[key] + limit, [key] + params + sort_values)
        total = query_all("SELECT count(*) AS n " + base, [key] + params)[0]["n"]
        add_due_info(orders, today)
        for order in orders:
            order["options"] = move_options(g.user, order)
            order["request_id"] = str(uuid.uuid4())     # lets the server ignore an accidental double submit
            if order["stage"] != "claimed":
                overdue += order["due_state"] == "overdue"
                due_today += order["due_state"] == "today"
        shown += total
        columns.append(dict(column, orders=orders, total=total))

    everything = query_all("SELECT count(*) AS n FROM orders")[0]["n"]
    all_tailors = query_all("SELECT tailor_id, full_name FROM tailors WHERE is_active ORDER BY full_name")
    return render_template("kanban.html", columns=columns, q=q, tailor=tailor, tailors=all_tailors, shown=shown, everything=everything,
                           overdue=overdue, due_today=due_today, is_owner=g.user["role"] == "owner", claimed_limit=CLAIMED_LIMIT)
