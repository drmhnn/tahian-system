"""Orders: list, Create Order, Order Details, payments, stage changes, assignment and the job slip."""
import re
import uuid
from urllib.parse import urlparse

from flask import Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request, url_for

from db import commit, execute, query_all, query_one, rollback
from helpers import business_today, due_state, late_text, qr_svg
from measurements import ALL_COLUMNS, find_current, record_values, same_values, save_new_version
from payments import add_payment, get_balance
from production import change_stage, move_options
import sms
from rules import (CATEGORY_TITLES, CUSTOM_GARMENT, GARMENTS, PAYMENT_METHODS, check_down_payment, check_garment,
                   check_measurements, check_order, clean_text, fields_for, like_pattern, parse_money, payment_kind)
from security import login_required, roles_required, safe_next_url
from views.customers import search_clause
from views.dashboard import ORDER_ROWS_SQL, add_due_info

bp = Blueprint("orders", __name__)

PAGE_SIZE = 25
STAGE_TABS = [("All", "All"), ("active", "Active"), ("in_progress", "In Progress"), ("ready", "Ready for Pickup"), ("claimed", "Claimed")]
STAGE_SQL = {
    "active": "stage <> 'claimed'",
    "in_progress": "stage = 'in_progress'",
    "ready": "stage = 'ready'",
    "claimed": "stage = 'claimed'",
}


# "Most urgent": 1) open Rush orders, earliest due date first; 2) other open orders, earliest due date first;
# 3) Claimed orders, most recently claimed first. The last item of each group is order_id, so the order never shuffles.
MOST_URGENT_SQL = """
    CASE WHEN stage = 'claimed' THEN 2 WHEN is_rush THEN 0 ELSE 1 END,
    CASE WHEN stage <> 'claimed' THEN due_date END ASC NULLS LAST,
    CASE WHEN stage = 'claimed' THEN claimed_date END DESC,
    CASE WHEN stage <> 'claimed' THEN order_id END ASC,
    order_id DESC"""
SORT_OPTIONS = [("default", "Newest first"), ("urgent", "Most urgent"), ("latest", "Due date: latest first")]
SORT_SQL = {
    "default": "order_id DESC",  # highest order number = created last
    "urgent": MOST_URGENT_SQL,
    "latest": "due_date DESC NULLS LAST, order_id DESC",
}


def active_tailors():
    return query_all("SELECT tailor_id, full_name FROM tailors WHERE is_active ORDER BY full_name")


# ---------------------------------------------------------------- list

@bp.route("/orders")
@roles_required("owner", "staff")
def index():
    today = business_today()
    stage = request.args.get("stage", "All")
    due = request.args.get("due", "any")
    pay = request.args.get("pay", "any")
    tailor = request.args.get("tailor", "all")
    sort = request.args.get("sort", "default")
    rush = request.args.get("rush") == "1"
    q = clean_text(request.args.get("q"))
    page = request.args.get("page", "1")
    page = int(page) if page.isdigit() and 0 < int(page) < 100000 else 1
    if stage not in STAGE_SQL:
        stage = "All"

    # Every filter adds a condition with %s placeholders; the values travel separately (never glued into the SQL).
    where, params = ["true"], []
    if stage in STAGE_SQL:
        where.append(STAGE_SQL[stage])
    if due == "today":
        where.append("due_date = %s"); params.append(today)
    elif due == "earlier":
        where.append("due_date < %s AND stage <> 'claimed'"); params.append(today)
    else:
        due = "any"
    if pay == "unpaid":
        where.append("balance > 0")
    elif pay == "paid":
        where.append("balance <= 0")
    else:
        pay = "any"
    if rush:
        where.append("is_rush")  # the same flag as the Rush badge; it combines with every other filter
    if tailor == "unassigned":
        where.append("tailor_id IS NULL")
    elif tailor.isdigit() and int(tailor) < 2_000_000_000:
        where.append("tailor_id = %s"); params.append(int(tailor))
    else:
        tailor = "all"
    if q:
        text = re.sub(r"(?i)^ord[\s-]*", "", q)
        like = like_pattern(q)
        if text.isdigit() and int(text) < 2_000_000_000:
            where.append("(order_id = %s OR lower(customer_name) LIKE %s)"); params += [int(text), like]
        else:
            where.append("lower(customer_name) LIKE %s"); params.append(like)

    order_by = SORT_SQL.get(sort)
    if order_by is None:
        sort, order_by = "default", SORT_SQL["default"]
    base = ("SELECT * FROM (" + ORDER_ROWS_SQL + ") listing WHERE " + " AND ".join(where))
    total = query_one("SELECT count(*) AS n FROM (" + base + ") counted", params)["n"]
    rows = query_all(base + " ORDER BY " + order_by + " LIMIT %s OFFSET %s", params + [PAGE_SIZE, (page - 1) * PAGE_SIZE])
    add_due_info(rows, today)

    counts = query_one(
        """SELECT count(*) AS total, count(*) FILTER (WHERE stage <> 'claimed') AS active,
                  count(*) FILTER (WHERE stage = 'in_progress') AS in_progress,
                  count(*) FILTER (WHERE stage = 'ready') AS ready, count(*) FILTER (WHERE stage = 'claimed') AS claimed
           FROM orders WHERE is_rush OR NOT %s""", (rush,))  # with "Rush only" on, the tab counts count Rush orders only
    filters = {"stage": stage, "due": due, "pay": pay, "tailor": tailor, "sort": sort, "rush": rush, "q": q}
    return render_template("orders.html", orders=rows, counts=counts, filters=filters, tabs=STAGE_TABS, sort_options=SORT_OPTIONS,
                           tailor_choices=[("all", "All Tailors")] + [(str(t["tailor_id"]), t["full_name"] + ("" if t["is_active"] else " (inactive)"))
                                                                     for t in query_all("SELECT tailor_id, full_name, is_active FROM tailors ORDER BY is_active DESC, full_name")] + [("unassigned", "Unassigned")],
                           total=total, page=page, pages=max(1, -(-total // PAGE_SIZE)), page_size=PAGE_SIZE)


# ---------------------------------------------------------------- create

def prefilled_customer(customer_id):
    row = query_one("SELECT customer_id, full_name, mobile_number, customer_type FROM customers WHERE customer_id = %s", (customer_id,))
    if row is None:
        return None
    from rules import format_mobile
    return {"id": row["customer_id"], "code": "C-%04d" % row["customer_id"], "name": row["full_name"],
            "mobile": format_mobile(row["mobile_number"]), "type": row["customer_type"]}


@bp.route("/orders/new")
@roles_required("owner", "staff")
def new():
    chosen = request.args.get("customer", "")
    customer = prefilled_customer(int(chosen)) if chosen.isdigit() and int(chosen) < 2_000_000_000 else None
    return render_template(
        "order_new.html", customer=customer, tailors=active_tailors(), today=business_today(),
        garment_names=list(GARMENTS) + [CUSTOM_GARMENT], garment_map=GARMENTS,
        field_sets={c: fields_for(c) for c in ("upper", "lower", "both")}, methods=PAYMENT_METHODS)


@bp.route("/orders/new", methods=["POST"])
@roles_required("owner", "staff")
def create():
    """Create an order. Everything below happens in ONE transaction: if anything fails, nothing is saved."""
    form = request.form
    today = business_today()
    errors = {}

    customer_text = form.get("customer_id", "")
    customer = None
    if customer_text.isdigit() and int(customer_text) < 2_000_000_000:
        customer = query_one("SELECT customer_id, customer_type FROM customers WHERE customer_id = %s", (int(customer_text),))
    if customer is None:
        errors["customer_id"] = "Choose a customer or add a new one."

    garment, category, garment_errors = check_garment(form)
    errors.update(garment_errors)
    individual = customer is None or customer["customer_type"] == "Individual"
    values, value_errors = check_measurements(form, category, required=individual)
    errors.update(value_errors)
    size_label = clean_text(form.get("size_label"))
    if len(size_label) > 30:
        errors["size_label"] = "Keep the size to 30 characters or fewer."
    clean, order_errors = check_order(form, today)
    errors.update(order_errors)
    down, method, pay_errors = check_down_payment(form, clean["total_price"])
    errors.update(pay_errors)

    if clean["tailor_id"] is not None and "tailor_id" not in errors:
        if query_one("SELECT 1 AS ok FROM tailors WHERE tailor_id = %s AND is_active", (clean["tailor_id"],)) is None:
            errors["tailor_id"] = "That tailor is not available. Choose another or Leave unassigned."
    if errors:
        return jsonify(ok=False, errors=errors), 422

    # 1) Measurements: reuse the saved record when the numbers are unchanged, otherwise save a new version.
    measurement_id = None
    if values:
        label = size_label if not individual else ""
        current = find_current(customer["customer_id"], garment, label)
        if current is not None and current["measurement_category"] == category and same_values(current, values):
            measurement_id = current["measurement_id"]
        else:
            measurement_id = save_new_version(customer["customer_id"], garment, category, values, label or None, "")
    # 2) The order itself.
    order = query_one(
        """INSERT INTO orders (customer_id, tailor_id, measurement_id, created_by, garment_type, quantity, design_notes,
                               total_price, stage, is_rush, order_date, due_date)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'in_progress', %s, %s, %s) RETURNING order_id""",
        (customer["customer_id"], clean["tailor_id"], measurement_id, g.user["user_id"], garment, clean["quantity"],
         clean["design_notes"], clean["total_price"], clean["is_rush"], today, clean["due_date"]))
    order_id = order["order_id"]
    # 3) The first entry of the stage history.
    execute("INSERT INTO order_stage_logs (order_id, user_id, previous_stage, new_stage) VALUES (%s, %s, NULL, 'in_progress')",
            (order_id, g.user["user_id"]))
    # 4) The down payment, if one was entered.
    if down is not None:
        kind = payment_kind(down, clean["total_price"], 0)
        execute("INSERT INTO payments (order_id, recorded_by, amount, payment_method, payment_kind, payment_date) VALUES (%s, %s, %s, %s, %s, %s)",
                (order_id, g.user["user_id"], down, method, kind, today))
    commit()
    flash("Order ORD %d was created." % order_id)
    return jsonify(ok=True, redirect=url_for("orders.detail", order_id=order_id))


# ---------------------------------------------------------------- details

def load_order(order_id):
    order = query_one(
        """SELECT o.*, c.full_name AS customer_name, c.mobile_number, c.customer_type, t.full_name AS tailor_name,
                  u.full_name AS created_by_name
           FROM orders o JOIN customers c ON c.customer_id = o.customer_id
           LEFT JOIN tailors t ON t.tailor_id = o.tailor_id LEFT JOIN users u ON u.user_id = o.created_by
           WHERE o.order_id = %s""", (order_id,))
    if order is None:
        abort(404, "We could not find that order.")
    return order


@bp.route("/orders/<int:order_id>")
@roles_required("owner", "staff")
def detail(order_id):
    from rules import format_mobile
    today = business_today()
    order = load_order(order_id)
    money = get_balance(order_id)
    order["balance"] = money["balance"]
    order["due_state"] = due_state(order["due_date"], today)
    order["late"] = late_text(order["due_date"], today) if order["due_state"] == "overdue" and order["stage"] != "claimed" else ""
    measurement = None
    if order["measurement_id"]:
        measurement = query_one("SELECT * FROM measurement_records WHERE measurement_id = %s", (order["measurement_id"],))
        measurement["numbers"] = record_values(measurement)
        measurement["category_title"] = CATEGORY_TITLES[measurement["measurement_category"]]
    payments = query_all(
        """SELECT p.*, u.full_name AS recorded_by_name FROM payments p JOIN users u ON u.user_id = p.recorded_by
           WHERE p.order_id = %s ORDER BY p.payment_id""", (order_id,))
    history = query_all(
        """SELECT l.*, u.full_name AS user_name FROM order_stage_logs l JOIN users u ON u.user_id = l.user_id
           WHERE l.order_id = %s ORDER BY l.log_id DESC""", (order_id,))
    latest_sms = sms.latest_notification(order_id)
    if latest_sms:
        latest_sms["shown"] = sms.effective_status(latest_sms)       # a long-pending row is shown as unknown
        latest_sms["label"] = sms.STATUS_LABELS[latest_sms["shown"]]
        latest_sms["can_retry"] = sms.can_retry(latest_sms)
    return render_template(
        "order_detail.html", sms=latest_sms, order=order, money=money, measurement=measurement, payments=payments, history=history,
        options=move_options(g.user, order), is_owner=g.user["role"] == "owner", tailors=active_tailors(),
        methods=PAYMENT_METHODS, ask_claim=request.args.get("claim") == "confirm", request_id=str(uuid.uuid4()),
        format_mobile=format_mobile)


@bp.route("/orders/<int:order_id>/payments", methods=["POST"])
@roles_required("owner", "staff")
def pay(order_id):
    load_order(order_id)
    amount = parse_money(request.form.get("amount"))
    method = request.form.get("payment_method", "")
    if amount is None:
        flash_error("Enter the payment amount (more than zero).")
    elif method not in PAYMENT_METHODS:
        flash_error("Choose Cash or GCash.")
    else:
        ok, message = add_payment(order_id, amount, method, g.user["user_id"])
        if ok:
            flash(message)
        else:
            flash_error(message)
    return redirect(url_for("orders.detail", order_id=order_id))


def flash_error(message):
    flash(message, "error")


@bp.route("/orders/<int:order_id>/stage", methods=["POST"])
@roles_required("owner", "staff", "tailor")
def move(order_id):
    """The one place that changes a stage: Order Details, the Kanban board and the Tailor workspace all post here."""
    form = request.form
    result, message = change_stage(
        order_id, form.get("new_stage", ""), g.user, form.get("expected_stage", ""),
        confirm_unpaid=form.get("confirm_unpaid") == "yes", request_id=form.get("request_id") or None)
    back = safe_next_url(form.get("next")) or url_for("orders.detail", order_id=order_id)
    if request.accept_mimetypes.best == "application/json":
        # The Tailor workspace's offline queue (tailorQueue() in tailor_work.html) asks for JSON, so it can tell "saved" from "refused".
        if result in ("ok", "duplicate"):
            flash(message)   # shown on the next page load, like the normal form
        return jsonify({"result": result, "message": message})
    if result == "confirm":
        # The balance warning is shown on Order Details; the person decides there.
        return redirect(url_for("orders.detail", order_id=order_id, claim="confirm"))
    if result in ("ok", "duplicate"):
        flash(message)
    else:
        flash_error(message)
    return redirect(back)


@bp.route("/orders/<int:order_id>/sms/retry", methods=["POST"])
@roles_required("owner", "staff")
def retry_sms(order_id):
    """Owner and Staff. Try the pickup SMS again after a failed or unknown result. Tailors are refused (403)."""
    load_order(order_id)
    ok, message = sms.retry_notification(order_id)
    flash(message) if ok else flash_error(message)
    return redirect(url_for("orders.detail", order_id=order_id))


@bp.route("/orders/<int:order_id>/assign", methods=["POST"])
@roles_required("owner", "staff")
def assign(order_id):
    """Owner and Staff. Assign, reassign or clear the tailor of an order that is not claimed yet. Tailors are refused (403)."""
    order = query_one("SELECT order_id, stage, tailor_id FROM orders WHERE order_id = %s FOR UPDATE", (order_id,))
    back = safe_next_url(request.form.get("next")) or url_for("orders.detail", order_id=order_id)
    if order is None:
        abort(404, "We could not find that order.")
    text = request.form.get("tailor_id", "").strip()
    tailor_id = int(text) if text.isdigit() and int(text) < 2_000_000_000 else None
    if text and tailor_id is None:
        flash_error("Choose a tailor or Leave unassigned.")
    elif order["stage"] == "claimed":
        rollback()
        flash_error("A claimed order can no longer be reassigned.")
    elif tailor_id is not None and query_one("SELECT 1 AS ok FROM tailors WHERE tailor_id = %s AND is_active", (tailor_id,)) is None:
        rollback()
        flash_error("That tailor is not available.")
    else:
        execute("UPDATE orders SET tailor_id = %s WHERE order_id = %s", (tailor_id, order_id))
        commit()
        flash("Tailor updated.")
    return redirect(back)


@bp.route("/orders/<int:order_id>/rush", methods=["POST"])
@roles_required("owner")
def rush(order_id):
    """Owner only. Mark or unmark an order that is not claimed yet as Rush."""
    order = query_one("SELECT is_rush, stage FROM orders WHERE order_id = %s FOR UPDATE", (order_id,))
    if order is None:
        abort(404, "We could not find that order.")
    if order["stage"] == "claimed":
        rollback()
        flash_error("A claimed order can no longer be changed.")
    else:
        execute("UPDATE orders SET is_rush = %s WHERE order_id = %s", (request.form.get("is_rush") == "yes", order_id))
        commit()
        flash("Rush setting updated.")
    return redirect(safe_next_url(request.form.get("next")) or url_for("orders.detail", order_id=order_id))


# ---------------------------------------------------------------- job slip

@bp.route("/orders/<int:order_id>/slip")
@roles_required("owner", "staff")
def slip(order_id):
    from rules import format_mobile
    order = load_order(order_id)
    money = get_balance(order_id)
    measurement = None
    if order["measurement_id"]:
        measurement = query_one("SELECT * FROM measurement_records WHERE measurement_id = %s", (order["measurement_id"],))
        measurement["numbers"] = record_values(measurement)
        measurement["category_title"] = CATEGORY_TITLES[measurement["measurement_category"]]
    # The QR code holds only this address: the configured base URL + /o/<order number>. Nothing private.
    scan_url = current_app.config["APP_BASE_URL"] + url_for("orders.scan", order_id=order_id)
    return render_template("job_slip.html", order=order, money=money, measurement=measurement, format_mobile=format_mobile,
                           qr=qr_svg(scan_url), scan_url=scan_url, is_local_url=urlparse(scan_url).hostname in ("127.0.0.1", "localhost"))


@bp.route("/o/<int:order_id>")
@login_required
def scan(order_id):
    """Where a job-slip QR code leads. It only opens a page; it never changes the order."""
    if g.user["role"] == "tailor":
        return redirect(url_for("tailor_work.one_order", order_id=order_id))
    return redirect(url_for("orders.detail", order_id=order_id))
