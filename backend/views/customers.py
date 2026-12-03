"""Customers: directory, registration, profile and measurements."""
import re

import psycopg
from flask import Blueprint, abort, g, jsonify, render_template, request, url_for

from db import commit, execute, query_all, query_one, rollback
from helpers import business_today, due_state, inches, late_text
from measurements import ALL_COLUMNS, history_for_customer, save_new_version
from rules import (CATEGORY_TITLES, CUSTOM_GARMENT, GARMENTS, check_customer, check_garment,
                   check_measurements, clean_text, fields_for, format_mobile)
from security import roles_required

bp = Blueprint("customers", __name__)


def find_possible_duplicates(name, mobile, exclude_id=0):
    """Other customers with the same name OR the same mobile number."""
    rows = query_all(
        """SELECT customer_id, full_name, mobile_number,
                  lower(btrim(full_name)) = lower(%s) AS same_name, mobile_number = %s AS same_mobile
           FROM customers
           WHERE (lower(btrim(full_name)) = lower(%s) OR mobile_number = %s) AND customer_id <> %s
           ORDER BY customer_id""",
        (name, mobile, name, mobile, exclude_id),
    )
    for row in rows:
        if row["same_name"] and row["same_mobile"]:
            row["reason"] = "same name and mobile number"
        elif row["same_name"]:
            row["reason"] = "same name"
        else:
            row["reason"] = "same mobile number"
    return rows


def duplicate_answer(duplicates):
    """The JSON the browser needs to show the 'possible duplicate' warning."""
    return jsonify(ok=False, duplicates=[{
        "id": d["customer_id"], "code": "C-%04d" % d["customer_id"], "name": d["full_name"],
        "mobile": format_mobile(d["mobile_number"]), "reason": d["reason"],
        "exact": d["same_name"] and d["same_mobile"], "url": url_for("customers.profile", customer_id=d["customer_id"]),
    } for d in duplicates]), 409


def search_words(text):
    """Turn what was typed in the search box into SQL search patterns."""
    text = clean_text(text)
    digits = re.sub(r"\D", "", text)
    id_match = re.fullmatch(r"(?:c-?)?0*(\d{1,9})", text.lower())
    like = "%" + text.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    return like, ("%" + digits + "%") if digits else None, int(id_match.group(1)) if id_match else 0


def search_clause(text):
    """('(name LIKE ... OR id = ... OR mobile LIKE ...)', params) for the customers table aliased c."""
    like, digit_like, customer_id = search_words(text)
    sql = "(lower(c.full_name) LIKE %s OR c.customer_id = %s" + (" OR c.mobile_number LIKE %s" if digit_like else "") + ")"
    return sql, [like, customer_id] + ([digit_like] if digit_like else [])


# ---------------------------------------------------------------- directory

@bp.route("/customers")
@roles_required("owner", "staff")
def index():
    q = clean_text(request.args.get("q"))
    type_filter = request.args.get("type", "All")
    if type_filter not in ("Individual", "Bulk"):
        type_filter = "All"

    where, params = ["true"], []
    if q:
        sql, found = search_clause(q)
        where.append(sql)
        params += found
    if type_filter != "All":
        where.append("c.customer_type = %s")
        params.append(type_filter)

    customers = query_all(
        """SELECT c.customer_id, c.full_name, c.mobile_number, c.customer_type,
                  (SELECT count(*) FROM orders o WHERE o.customer_id = c.customer_id) AS order_count,
                  EXISTS (SELECT 1 FROM measurement_records m WHERE m.customer_id = c.customer_id AND m.is_current) AS has_measurements
           FROM customers c WHERE """ + " AND ".join(where) + " ORDER BY c.customer_id DESC",
        params,
    )  # newest registered customers first
    counts = query_one(
        """SELECT count(*) AS total, count(*) FILTER (WHERE customer_type = 'Individual') AS individual,
                  count(*) FILTER (WHERE customer_type = 'Bulk') AS bulk FROM customers""")
    return render_template("customers.html", customers=customers, counts=counts, q=q, type_filter=type_filter,
                           format_mobile=format_mobile)


# ---------------------------------------------------------------- register

@bp.route("/customers/new", methods=["POST"])
@roles_required("owner", "staff")
def register():
    """Called by the Add Customer pop-up. Answers with JSON."""
    clean, errors = check_customer(request.form)
    if errors:
        return jsonify(ok=False, errors=errors), 422

    duplicates = find_possible_duplicates(clean["name"], clean["mobile"])
    exact = [d for d in duplicates if d["same_name"] and d["same_mobile"]]
    confirmed = request.form.get("confirm_duplicate") == "yes"
    if exact or (duplicates and not confirmed):
        return duplicate_answer(exact or duplicates)

    try:
        row = query_one(
            "INSERT INTO customers (full_name, mobile_number, customer_type) VALUES (%s, %s, %s) RETURNING customer_id",
            (clean["name"], clean["mobile"], clean["customer_type"]))
        commit()
    except psycopg.errors.UniqueViolation:  # someone registered the same person a moment ago
        rollback()
        return jsonify(ok=False, errors={"name": "This customer is already registered."}), 422

    customer_id = row["customer_id"]
    return jsonify(ok=True, customer={
        "id": customer_id, "code": "C-%04d" % customer_id, "name": clean["name"], "mobile": format_mobile(clean["mobile"]),
        "type": clean["customer_type"],
    }, profile_url=url_for("customers.profile", customer_id=customer_id))


# ---------------------------------------------------------------- profile

def load_customer(customer_id):
    customer = query_one("SELECT * FROM customers WHERE customer_id = %s", (customer_id,))
    if customer is None:
        abort(404, "We could not find a customer with that ID.")
    return customer


@bp.route("/customers/<int:customer_id>")
@roles_required("owner", "staff")
def profile(customer_id):
    customer = load_customer(customer_id)
    today = business_today()
    history = history_for_customer(customer_id)
    current = [r for r in history if r["is_current"]]
    groups = [(CATEGORY_TITLES[c], [r for r in current if r["measurement_category"] == c])
              for c in ("upper", "lower", "both")]
    orders = query_all(
        """SELECT o.order_id, o.garment_type, o.order_date, o.due_date, o.stage, o.is_rush, o.total_price,
                  o.total_price - coalesce((SELECT sum(amount) FROM payments p WHERE p.order_id = o.order_id), 0) AS balance
           FROM orders o WHERE o.customer_id = %s ORDER BY o.order_id DESC""",
        (customer_id,))
    for order in orders:
        order["overdue"] = order["stage"] != "claimed" and due_state(order["due_date"], today) == "overdue"
    owing = [o for o in orders if o["balance"] > 0]
    # The saved measurements as plain data, so the Update buttons can pre-fill the pop-up.
    current_json = {r["measurement_id"]: {
        "garment": r["garment_type"], "category": r["measurement_category"],
        "values": {column: inches(r[column]) for column in ALL_COLUMNS},
    } for r in current}
    return render_template(
        "customer_profile.html", customer=customer, history=history, groups=groups, orders=orders,
        outstanding=sum((o["balance"] for o in owing), 0), owing_count=len(owing),
        has_orders=bool(orders), garment_names=list(GARMENTS) + [CUSTOM_GARMENT], format_mobile=format_mobile,
        garment_map=GARMENTS, field_sets={c: fields_for(c) for c in ("upper", "lower", "both")}, current_json=current_json)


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

    duplicates = find_possible_duplicates(clean["name"], clean["mobile"], customer_id)
    exact = [d for d in duplicates if d["same_name"] and d["same_mobile"]]
    if exact or (duplicates and request.form.get("confirm_duplicate") != "yes"):
        return duplicate_answer(exact or duplicates)
    try:
        execute("UPDATE customers SET full_name = %s, mobile_number = %s, customer_type = %s WHERE customer_id = %s",
                (clean["name"], clean["mobile"], clean["customer_type"], customer_id))
        commit()
    except psycopg.errors.UniqueViolation:
        rollback()
        return jsonify(ok=False, errors={"name": "Another customer already has this name and number."}), 422
    return jsonify(ok=True, profile_url=url_for("customers.profile", customer_id=customer_id))


# ---------------------------------------------------------------- measurements

@bp.route("/customers/<int:customer_id>/measurements", methods=["POST"])
@roles_required("owner", "staff")
def add_measurements(customer_id):
    """Save measurements as a NEW version. Older versions stay in the history."""
    customer = load_customer(customer_id)
    if customer["customer_type"] == "Bulk":
        return jsonify(ok=False, errors={"garment_type": "Bulk customers are measured per size on each order."}), 422
    garment, category, errors = check_garment(request.form)
    values, value_errors = check_measurements(request.form, category, required=True)
    errors.update(value_errors)
    if errors:
        return jsonify(ok=False, errors=errors), 422
    save_new_version(customer_id, garment, category, values, None, clean_text(request.form.get("notes")))
    commit()
    return jsonify(ok=True, profile_url=url_for("customers.profile", customer_id=customer_id))


@bp.route("/customers/<int:customer_id>/measurements.json")
@roles_required("owner", "staff")
def measurements_json(customer_id):
    """The customer's current saved measurements, for the Create Order page to reuse."""
    load_customer(customer_id)
    records = [r for r in history_for_customer(customer_id) if r["is_current"]]
    return jsonify([{
        "id": r["measurement_id"], "garment": r["garment_type"], "category": r["measurement_category"],
        "size": r["size_label"] or "", "date": r["recorded_date"].isoformat(),
        "values": {column: (str(r[column]).rstrip("0").rstrip(".") if r[column] is not None else "")
                   for column in ("shoulder", "chest", "length", "sleeve", "waist", "hips", "pants_length", "inseam")},
    } for r in records])


@bp.route("/customers/search.json")
@roles_required("owner", "staff")
def search_json():
    """Matches for the customer picker on Create Order (newest first, at most 8)."""
    q = clean_text(request.args.get("q"))
    where, params = "true", []
    if q:
        where, params = search_clause(q)
    rows = query_all(
        "SELECT c.customer_id, c.full_name, c.mobile_number, c.customer_type FROM customers c WHERE "
        + where + " ORDER BY c.customer_id DESC LIMIT 8", params)
    return jsonify([{"id": r["customer_id"], "code": "C-%04d" % r["customer_id"], "name": r["full_name"],
                     "mobile": format_mobile(r["mobile_number"]), "type": r["customer_type"]} for r in rows])
