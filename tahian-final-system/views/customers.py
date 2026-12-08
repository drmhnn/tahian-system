"""Customers: directory, registration, profile, edit and measurements."""
import re

import psycopg
from flask import Blueprint, abort, jsonify, render_template, request, url_for

from db import commit, execute, query_all, query_one, rollback
from helpers import business_today, cust_id, due_state, format_mobile, inches
from measurements import history_for_customer, save_new_version
from rules import (ALL_COLUMNS, CUSTOM_GARMENT, GARMENTS, check_customer, check_garment, check_measurements, clean_text,
                   fields_for, like_pattern)
from security import roles_required

bp = Blueprint("customers", __name__)


def customer_card(row):
    return {"id": row["customer_id"], "code": cust_id(row["customer_id"]), "name": row["full_name"],
            "mobile": format_mobile(row["mobile_number"]), "type": row["customer_type"]}


def measurement_card(record):
    return {"id": record["measurement_id"], "garment": record["garment_type"], "category": record["measurement_category"],
            "size": record["size_label"] or "", "date": record["recorded_date"].isoformat(),
            "values": {column: inches(record[column]) for column in ALL_COLUMNS}}


def search_clause(text):
    """SQL condition and values that find customers (table alias c) by name, customer ID (C-0012 or 12) or mobile digits."""
    digits = re.sub(r"\D", "", text)
    id_match = re.fullmatch(r"(?:c-?)?0*(\d{1,9})", text.lower())
    sql = "(lower(c.full_name) LIKE %s OR c.customer_id = %s"
    params = [like_pattern(text), int(id_match.group(1)) if id_match else 0]
    if digits:
        sql += " OR c.mobile_number LIKE %s"
        params.append("%" + digits + "%")
    return sql + ")", params


def duplicate_answer(clean, exclude_id=0):
    """Other customers with the same name or mobile number. Returns a 409 JSON answer, or None when saving may go ahead.
    An exact match (same name AND number) is always refused; a partial one only until the person confirms."""
    rows = query_all(
        """SELECT customer_id, full_name, mobile_number, lower(btrim(full_name)) = lower(%s) AS same_name, mobile_number = %s AS same_mobile
           FROM customers WHERE (lower(btrim(full_name)) = lower(%s) OR mobile_number = %s) AND customer_id <> %s ORDER BY customer_id""",
        (clean["name"], clean["mobile"], clean["name"], clean["mobile"], exclude_id))
    exact = [row for row in rows if row["same_name"] and row["same_mobile"]]
    if not exact and (not rows or request.form.get("confirm_duplicate") == "yes"):
        return None
    duplicates = []
    for row in exact or rows:
        if row["same_name"] and row["same_mobile"]:
            reason = "same name and mobile number"
        else:
            reason = "same name" if row["same_name"] else "same mobile number"
        duplicates.append({"id": row["customer_id"], "code": cust_id(row["customer_id"]), "name": row["full_name"],
                           "mobile": format_mobile(row["mobile_number"]), "reason": reason, "exact": bool(exact),
                           "url": url_for("customers.profile", customer_id=row["customer_id"])})
    return jsonify(ok=False, duplicates=duplicates), 409


def load_customer(customer_id):
    customer = query_one("SELECT * FROM customers WHERE customer_id = %s", (customer_id,))
    if customer is None:
        abort(404, "We could not find a customer with that ID.")
    return customer


@bp.route("/customers")
@roles_required("owner", "staff")
def index():
    q = clean_text(request.args.get("q"))
    type_filter = request.args.get("type", "All")
    where, params = ["true"], []
    if q:
        sql, values = search_clause(q)
        where.append(sql)
        params += values
    if type_filter in ("Individual", "Bulk"):
        where.append("c.customer_type = %s")
        params.append(type_filter)
    else:
        type_filter = "All"
    customers = query_all(
        """SELECT c.customer_id, c.full_name, c.mobile_number, c.customer_type,
                  (SELECT count(*) FROM orders o WHERE o.customer_id = c.customer_id) AS order_count,
                  EXISTS (SELECT 1 FROM measurement_records m WHERE m.customer_id = c.customer_id AND m.is_current) AS has_measurements
           FROM customers c WHERE """ + " AND ".join(where) + " ORDER BY c.customer_id DESC", params)
    counts = query_one("""SELECT count(*) AS total, count(*) FILTER (WHERE customer_type = 'Individual') AS individual,
                                 count(*) FILTER (WHERE customer_type = 'Bulk') AS bulk FROM customers""")
    return render_template("customers.html", customers=customers, counts=counts, q=q, type_filter=type_filter)


@bp.route("/customers/new", methods=["POST"])
@roles_required("owner", "staff")
def register():
    clean, errors = check_customer(request.form)
    if errors:
        return jsonify(ok=False, errors=errors), 422
    duplicates = duplicate_answer(clean)
    if duplicates:
        return duplicates
    try:
        row = query_one("""INSERT INTO customers (full_name, mobile_number, customer_type) VALUES (%s, %s, %s)
                           RETURNING customer_id, full_name, mobile_number, customer_type""",
                        (clean["name"], clean["mobile"], clean["customer_type"]))
        commit()
    except psycopg.errors.UniqueViolation:     # the same person was registered a moment ago
        rollback()
        return jsonify(ok=False, errors={"name": "This customer is already registered."}), 422
    return jsonify(ok=True, customer=customer_card(row), redirect=url_for("customers.profile", customer_id=row["customer_id"]))


@bp.route("/customers/<int:customer_id>")
@roles_required("owner", "staff")
def profile(customer_id):
    customer = load_customer(customer_id)
    today = business_today()
    history = history_for_customer(customer_id)
    orders = query_all(
        """SELECT o.order_id, o.garment_type, o.order_date, o.due_date, o.stage, o.is_rush, o.total_price,
                  o.total_price - coalesce((SELECT sum(amount) FROM payments p WHERE p.order_id = o.order_id), 0) AS balance
           FROM orders o WHERE o.customer_id = %s ORDER BY o.order_id DESC""", (customer_id,))
    for order in orders:
        order["overdue"] = order["stage"] != "claimed" and due_state(order["due_date"], today) == "overdue"
    for record in history:
        record["card"] = measurement_card(record)
    owing = [order for order in orders if order["balance"] > 0]
    return render_template(
        "customer_profile.html", customer=customer, history=history, current=[r for r in history if r["is_current"]], orders=orders,
        outstanding=sum(order["balance"] for order in owing), owing_count=len(owing),
        garment_names=list(GARMENTS) + [CUSTOM_GARMENT], garment_map=GARMENTS, field_sets={c: fields_for(c) for c in ("upper", "lower", "both")})


@bp.route("/customers/<int:customer_id>/edit", methods=["POST"])
@roles_required("owner", "staff")
def edit(customer_id):
    customer = load_customer(customer_id)
    clean, errors = check_customer(request.form)
    has_orders = query_one("SELECT 1 AS yes FROM orders WHERE customer_id = %s LIMIT 1", (customer_id,)) is not None
    if has_orders and clean["customer_type"] != customer["customer_type"]:
        errors["customer_type"] = "The type cannot change because this customer already has orders."
    if errors:
        return jsonify(ok=False, errors=errors), 422
    duplicates = duplicate_answer(clean, customer_id)
    if duplicates:
        return duplicates
    try:
        execute("UPDATE customers SET full_name = %s, mobile_number = %s, customer_type = %s WHERE customer_id = %s",
                (clean["name"], clean["mobile"], clean["customer_type"], customer_id))
        commit()
    except psycopg.errors.UniqueViolation:
        rollback()
        return jsonify(ok=False, errors={"name": "Another customer already has this name and number."}), 422
    return jsonify(ok=True, redirect=url_for("customers.profile", customer_id=customer_id))


@bp.route("/customers/<int:customer_id>/measurements", methods=["POST"])
@roles_required("owner", "staff")
def add_measurements(customer_id):
    """Saves a NEW version; older versions stay in the history."""
    if load_customer(customer_id)["customer_type"] == "Bulk":
        return jsonify(ok=False, errors={"garment_type": "Bulk customers are measured per size on each order."}), 422
    garment, category, errors = check_garment(request.form)
    values, value_errors = check_measurements(request.form, category, required=True)
    errors.update(value_errors)
    if errors:
        return jsonify(ok=False, errors=errors), 422
    save_new_version(customer_id, garment, category, values, None, clean_text(request.form.get("notes")))
    commit()
    return jsonify(ok=True, redirect=url_for("customers.profile", customer_id=customer_id))


@bp.route("/customers/<int:customer_id>/measurements.json")
@roles_required("owner", "staff")
def measurements_json(customer_id):
    load_customer(customer_id)
    return jsonify([measurement_card(r) for r in history_for_customer(customer_id) if r["is_current"]])


@bp.route("/customers/search.json")
@roles_required("owner", "staff")
def search_json():
    q = clean_text(request.args.get("q"))
    where, params = search_clause(q) if q else ("true", [])
    rows = query_all("SELECT c.customer_id, c.full_name, c.mobile_number, c.customer_type FROM customers c WHERE " + where
                     + " ORDER BY c.customer_id DESC LIMIT 8", params)
    return jsonify([customer_card(row) for row in rows])
