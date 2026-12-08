"""Orders: list, Create Order, Order Details, payments, stage changes, tailor assignment, Rush, job slip and QR scans."""
import re
import uuid
from urllib.parse import urlparse

from flask import Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request, url_for

import sms
from db import commit, execute, query_all, query_one, rollback
from helpers import business_today, qr_svg
from measurements import find_current, load_measurement, same_values, save_new_version
from payments import add_payment, get_balance
from production import change_stage, move_options
from rules import (CUSTOM_GARMENT, GARMENTS, PAYMENT_METHODS, check_down_payment, check_garment, check_measurements,
                   check_order, clean_text, fields_for, like_pattern, parse_id, parse_money)
from security import ALL_ROLES, roles_required, safe_next_url
from views.customers import customer_card
from views.dashboard import DEADLINE_SORT, ORDER_ROWS_SQL, add_due_info

bp = Blueprint("orders", __name__)

PAGE_SIZE = 25
STAGE_TABS = [("All", "All"), ("active", "Active"), ("in_progress", "In Progress"), ("ready", "Ready for Pickup"), ("claimed", "Claimed")]
STAGE_SQL = {"active": "stage <> 'claimed'", "in_progress": "stage = 'in_progress'", "ready": "stage = 'ready'", "claimed": "stage = 'claimed'"}
SORT_OPTIONS = [("default", "Newest first"), ("urgent", "Most urgent"), ("latest", "Due date: latest first")]
SORT_SQL = {
    "default": "order_id DESC",
    # Most urgent: open orders by deadline (DEADLINE_SORT), then Claimed orders, latest claim first.
    "urgent": "(stage = 'claimed'), claimed_date DESC, " + DEADLINE_SORT,
    "latest": "due_date DESC NULLS LAST, order_id DESC",
}


def active_tailors():
    return query_all("SELECT tailor_id, full_name FROM tailors WHERE is_active ORDER BY full_name")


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


@bp.route("/orders")
@roles_required("owner", "staff")
def index():
    today = business_today()
    args = request.args
    stage = args.get("stage") if args.get("stage") in STAGE_SQL else "All"
    due = args.get("due") if args.get("due") in ("today", "earlier") else "any"
    pay = args.get("pay") if args.get("pay") in ("unpaid", "paid") else "any"
    sort = args.get("sort") if args.get("sort") in SORT_SQL else "default"
    tailor = args.get("tailor", "all")
    rush = args.get("rush") == "1"
    q = clean_text(args.get("q"))
    page = parse_id(args.get("page")) or 1

    # Every filter adds a condition with %s placeholders; the values travel separately, never glued into the SQL.
    where, params = ["true"], []
    if stage != "All":
        where.append(STAGE_SQL[stage])
    if due == "today":
        where.append("due_date = %s")
        params.append(today)
    elif due == "earlier":
        where.append("due_date < %s AND stage <> 'claimed'")
        params.append(today)
    if pay == "unpaid":
        where.append("balance > 0")
    elif pay == "paid":
        where.append("balance <= 0")
    if rush:
        where.append("is_rush")
    if tailor == "unassigned":
        where.append("tailor_id IS NULL")
    elif parse_id(tailor) is not None:
        where.append("tailor_id = %s")
        params.append(parse_id(tailor))
    else:
        tailor = "all"
    if q:
        # The ID shown on screen is "ORD 1047", so "or", "ord 104" and "104" all match it; spaces and hyphens are ignored.
        where.append("('ord' || order_id::text LIKE %s OR lower(customer_name) LIKE %s)")
        params += [like_pattern(re.sub(r"[\s-]+", "", q)), like_pattern(q)]

    listing = "SELECT * FROM (" + ORDER_ROWS_SQL + ") listing WHERE " + " AND ".join(where)
    total = query_one("SELECT count(*) AS n FROM (" + listing + ") counted", params)["n"]
    rows = query_all(listing + " ORDER BY " + SORT_SQL[sort] + " LIMIT %s OFFSET %s", params + [PAGE_SIZE, (page - 1) * PAGE_SIZE])
    # With "Rush only" on, the tab counts count Rush orders only.
    counts = query_one("""SELECT count(*) AS "All", count(*) FILTER (WHERE stage <> 'claimed') AS active,
                                 count(*) FILTER (WHERE stage = 'in_progress') AS in_progress,
                                 count(*) FILTER (WHERE stage = 'ready') AS ready, count(*) FILTER (WHERE stage = 'claimed') AS claimed
                          FROM orders WHERE is_rush OR NOT %s""", (rush,))
    tailors = query_all("SELECT tailor_id, full_name, is_active FROM tailors ORDER BY is_active DESC, full_name")
    tailor_choices = [("all", "All Tailors")] + [(str(t["tailor_id"]), t["full_name"] + ("" if t["is_active"] else " (inactive)")) for t in tailors]
    # The filters that differ from the defaults, so every link on the page can keep them.
    link_args = {"stage": stage, "due": due, "pay": pay, "tailor": tailor, "sort": sort, "rush": "1" if rush else None, "q": q or None}
    link_args = {key: value for key, value in link_args.items() if value not in ("All", "any", "all", "default", None)}
    filters = {"stage": stage, "due": due, "pay": pay, "tailor": tailor, "sort": sort, "rush": rush, "q": q}
    return render_template(
        "orders.html", orders=add_due_info(rows, today), counts=counts, filters=filters, link_args=link_args, tabs=STAGE_TABS,
        sort_options=SORT_OPTIONS, tailor_choices=tailor_choices + [("unassigned", "Unassigned")], total=total, page=page,
        pages=max(1, -(-total // PAGE_SIZE)))


@bp.route("/orders/new")
@roles_required("owner", "staff")
def new():
    customer_id = parse_id(request.args.get("customer"))
    customer = query_one("SELECT * FROM customers WHERE customer_id = %s", (customer_id,)) if customer_id else None
    return render_template(
        "order_new.html", customer=customer_card(customer) if customer else None, tailors=active_tailors(), today=business_today(),
        garment_names=list(GARMENTS) + [CUSTOM_GARMENT], garment_map=GARMENTS,
        field_sets={c: fields_for(c) for c in ("upper", "lower", "both")}, methods=PAYMENT_METHODS)


@bp.route("/orders/new", methods=["POST"])
@roles_required("owner", "staff")
def create():
    """Everything below happens in ONE transaction: if any step fails, nothing is saved."""
    form = request.form
    today = business_today()
    errors = {}
    customer_id = parse_id(form.get("customer_id"))
    customer = query_one("SELECT customer_id, customer_type FROM customers WHERE customer_id = %s", (customer_id,)) if customer_id else None
    if customer is None:
        errors["customer_id"] = "Choose a customer or add a new one."
    garment, category, garment_errors = check_garment(form)
    individual = customer is None or customer["customer_type"] == "Individual"
    values, value_errors = check_measurements(form, category, required=individual)
    size_label = clean_text(form.get("size_label"))
    if len(size_label) > 30:
        errors["size_label"] = "Keep the size to 30 characters or fewer."
    clean, order_errors = check_order(form, today)
    down, method, pay_errors = check_down_payment(form, clean["total_price"])
    for problems in (garment_errors, value_errors, order_errors, pay_errors):
        errors.update(problems)
    if clean["tailor_id"] is not None and not query_one("SELECT 1 AS ok FROM tailors WHERE tailor_id = %s AND is_active", (clean["tailor_id"],)):
        errors["tailor_id"] = "That tailor is not available. Choose another or Leave unassigned."
    if errors:
        return jsonify(ok=False, errors=errors), 422

    # 1) Measurements: reuse the saved record when the numbers are unchanged, otherwise save a new version.
    measurement_id = None
    if values:
        label = "" if individual else size_label
        current = find_current(customer_id, garment, label)
        if current and current["measurement_category"] == category and same_values(current, values):
            measurement_id = current["measurement_id"]
        else:
            measurement_id = save_new_version(customer_id, garment, category, values, label, "")
    # 2) The order and the first entry of its stage history.
    order_id = query_one(
        """INSERT INTO orders (customer_id, tailor_id, measurement_id, created_by, garment_type, quantity, design_notes,
                               total_price, stage, is_rush, order_date, due_date)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'in_progress', %s, %s, %s) RETURNING order_id""",
        (customer_id, clean["tailor_id"], measurement_id, g.user["user_id"], garment, clean["quantity"], clean["design_notes"],
         clean["total_price"], clean["is_rush"], today, clean["due_date"]))["order_id"]
    execute("INSERT INTO order_stage_logs (order_id, user_id, previous_stage, new_stage) VALUES (%s, %s, NULL, 'in_progress')",
            (order_id, g.user["user_id"]))
    # 3) The down payment, if one was entered.
    if down is not None:
        add_payment(order_id, down, method, g.user["user_id"])
    commit()
    flash("Order ORD %d was created." % order_id)
    return jsonify(ok=True, redirect=url_for("orders.detail", order_id=order_id))


@bp.route("/orders/<int:order_id>")
@roles_required("owner", "staff")
def detail(order_id):
    today = business_today()
    order = load_order(order_id)
    money = get_balance(order_id)
    order["balance"] = money["balance"]
    add_due_info([order], today)
    payments = query_all("""SELECT p.*, u.full_name AS recorded_by_name FROM payments p JOIN users u ON u.user_id = p.recorded_by
                            WHERE p.order_id = %s ORDER BY p.payment_id""", (order_id,))
    history = query_all("""SELECT l.*, u.full_name AS user_name FROM order_stage_logs l JOIN users u ON u.user_id = l.user_id
                           WHERE l.order_id = %s ORDER BY l.log_id DESC""", (order_id,))
    notice = sms.latest_notification(order_id)
    # With no saved SMS yet, an order still in progress shows what the text will say (it is not stored or sent).
    preview = sms.build_message(order_id) if notice is None and order["stage"] == "in_progress" else None
    return render_template(
        "order_detail.html", order=order, money=money, measurement=load_measurement(order["measurement_id"]), payments=payments,
        history=history, sms=notice, preview=preview, options=move_options(g.user, order), tailors=active_tailors(),
        methods=PAYMENT_METHODS, ask_claim=request.args.get("claim") == "confirm", request_id=str(uuid.uuid4()))


@bp.route("/orders/<int:order_id>/payments", methods=["POST"])
@roles_required("owner", "staff")
def pay(order_id):
    load_order(order_id)
    amount = parse_money(request.form.get("amount"))
    method = request.form.get("payment_method", "")
    if amount is None:
        problem = "Enter the payment amount (more than zero)."
    elif method not in PAYMENT_METHODS:
        problem = "Choose Cash or GCash."
    else:
        problem = add_payment(order_id, amount, method, g.user["user_id"])
    if problem:
        rollback()
        flash(problem, "error")
        # The pop-up opens again with what was typed (and the message inside it), so a refused payment loses nothing.
        return redirect(url_for("orders.detail", order_id=order_id, pay=1, amount=request.form.get("amount", "")[:20], method=method))
    else:
        commit()
        flash("Payment recorded.")
    return redirect(url_for("orders.detail", order_id=order_id))


@bp.route("/orders/<int:order_id>/stage", methods=["POST"])
@roles_required(*ALL_ROLES)
def move(order_id):
    """The one place that changes a stage: Order Details, the Kanban board and My Work all post here."""
    form = request.form
    result, message = change_stage(order_id, form.get("new_stage", ""), g.user, form.get("expected_stage", ""),
                                   confirm_unpaid=form.get("confirm_unpaid") == "yes", request_id=form.get("request_id") or None)
    saved = result in ("ok", "duplicate")
    if request.accept_mimetypes.best == "application/json":
        # My Work's offline queue asks for JSON, so it can tell "saved" from "refused".
        if saved:
            flash(message)
        return jsonify({"result": result, "message": message})
    if result == "confirm":
        return redirect(url_for("orders.detail", order_id=order_id, claim="confirm"))
    flash(message, "message" if saved else "error")
    return redirect(safe_next_url(form.get("next")) or url_for("orders.detail", order_id=order_id))


@bp.route("/orders/<int:order_id>/sms/retry", methods=["POST"])
@roles_required("owner", "staff")
def retry_sms(order_id):
    load_order(order_id)
    ok, message = sms.retry_notification(order_id)
    flash(message, "message" if ok else "error")
    return redirect(url_for("orders.detail", order_id=order_id))


@bp.route("/orders/<int:order_id>/assign", methods=["POST"])
@roles_required("owner", "staff")
def assign(order_id):
    """Assign, change or clear the tailor of an order that is not claimed yet."""
    order = query_one("SELECT stage FROM orders WHERE order_id = %s FOR UPDATE", (order_id,))
    if order is None:
        abort(404, "We could not find that order.")
    text = request.form.get("tailor_id", "").strip()
    tailor_id = parse_id(text)
    if text and tailor_id is None:
        problem = "Choose a tailor or Leave unassigned."
    elif order["stage"] == "claimed":
        problem = "A claimed order can no longer be reassigned."
    elif tailor_id is not None and not query_one("SELECT 1 AS ok FROM tailors WHERE tailor_id = %s AND is_active", (tailor_id,)):
        problem = "That tailor is not available."
    else:
        problem = None
        execute("UPDATE orders SET tailor_id = %s WHERE order_id = %s", (tailor_id, order_id))
        commit()
    flash(problem or "Tailor updated.", "error" if problem else "message")
    return redirect(safe_next_url(request.form.get("next")) or url_for("orders.detail", order_id=order_id))


@bp.route("/orders/<int:order_id>/rush", methods=["POST"])
@roles_required("owner")
def rush(order_id):
    order = query_one("SELECT stage FROM orders WHERE order_id = %s FOR UPDATE", (order_id,))
    if order is None:
        abort(404, "We could not find that order.")
    if order["stage"] == "claimed":
        flash("A claimed order can no longer be changed.", "error")
    else:
        execute("UPDATE orders SET is_rush = %s WHERE order_id = %s", (request.form.get("is_rush") == "yes", order_id))
        commit()
        flash("Rush setting updated.")
    return redirect(url_for("orders.detail", order_id=order_id))


@bp.route("/orders/<int:order_id>/slip")
@roles_required("owner", "staff")
def slip(order_id):
    order = load_order(order_id)
    # The QR code holds only this address: the configured base URL + /o/<order number>. Nothing private.
    scan_url = current_app.config["APP_BASE_URL"] + url_for("orders.scan", order_id=order_id)
    return render_template("job_slip.html", order=order, money=get_balance(order_id), measurement=load_measurement(order["measurement_id"]),
                           qr=qr_svg(scan_url), scan_url=scan_url, is_local_url=urlparse(scan_url).hostname in ("127.0.0.1", "localhost"))


@bp.route("/o/<int:order_id>")
@roles_required(*ALL_ROLES)
def scan(order_id):
    """Where a job-slip QR code leads. It only opens a page; the order changes only when someone presses a button."""
    if g.user["role"] == "tailor":
        return redirect(url_for("tailor_work.one_order", order_id=order_id))
    return redirect(url_for("orders.detail", order_id=order_id))
