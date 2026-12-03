"""Global search (the box in the page header). It only READS data and returns a short JSON list for the browser.
What a person may find depends on their role, so results never show more than their own pages already show:
  Owner  : customers, orders, materials, tailors      Staff : customers, orders, materials
  Tailor : only the orders assigned to them (nothing about other tailors, customers' lists, stock or money)
No payment or price information is ever returned."""
import re

from flask import Blueprint, g, jsonify, request, url_for

from db import query_all, query_one
from helpers import STAGE_LABELS, cust_id, inches
from rules import clean_text, like_pattern, format_mobile
from security import login_required
from views.customers import search_clause

bp = Blueprint("search", __name__)

MIN_LETTERS = 2           # a one-letter search would match almost everything
PER_GROUP = 4             # results shown per group (the real total is sent too)


def find(select, source, params, order, make_item):
    """Run one search group: up to PER_GROUP rows plus the real total. `source` is 'FROM ... WHERE ...' (with %s placeholders)."""
    rows = query_all("SELECT " + select + " " + source + " ORDER BY " + order + " LIMIT %s", params + [PER_GROUP])
    total = query_one("SELECT count(*) AS n " + source, params)["n"]
    return total, [make_item(row) for row in rows]


@bp.route("/search.json")
@login_required
def results():
    text = clean_text(request.args.get("q"))[:60]
    if len(text) < MIN_LETTERS:
        return jsonify(short=True, groups=[])
    like = like_pattern(text)
    digits = re.sub(r"\D", "", text)                       # "ORD 1042" -> "1042"
    order_id_like = "%" + digits + "%" if digits else like
    role = g.user["role"]
    groups = []

    # Orders. Tailors only search their own unfinished orders (the ones on their My Work page).
    order_source = ("FROM orders o JOIN customers c ON c.customer_id = o.customer_id WHERE "
                    "(o.order_id::text LIKE %s OR lower(c.full_name) LIKE %s OR lower(o.garment_type) LIKE %s)")
    order_params = [order_id_like, like, like]
    if role == "tailor":
        if g.user["tailor_id"] is None:
            return jsonify(short=False, groups=[])
        order_source += " AND o.tailor_id = %s AND o.stage <> 'claimed'"
        order_params.append(g.user["tailor_id"])
        order_url = lambda row: url_for("tailor_work.index")           # tailors have no Order Details page
    else:
        order_url = lambda row: url_for("orders.detail", order_id=row["order_id"])
    groups.append(("Orders", *find(
        "o.order_id, o.garment_type, o.stage, c.full_name", order_source, order_params, "o.order_id DESC",
        lambda row: {"title": "ORD %d · %s" % (row["order_id"], row["full_name"]),
                     "sub": "%s · %s" % (row["garment_type"], STAGE_LABELS[row["stage"]]), "url": order_url(row)})))

    if role in ("owner", "staff"):
        clause, clause_params = search_clause(text)
        groups.insert(0, ("Customers", *find(
            "c.customer_id, c.full_name, c.customer_type, c.mobile_number", "FROM customers c WHERE " + clause, clause_params, "c.full_name",
            lambda row: {"title": row["full_name"], "url": url_for("customers.profile", customer_id=row["customer_id"]),
                         "sub": " · ".join([cust_id(row["customer_id"]), row["customer_type"]] + ([format_mobile(row["mobile_number"])] if row["mobile_number"] else []))})))
        groups.append(("Materials", *find(
            "name, specification, location, current_qty, unit",
            "FROM inventory_items WHERE lower(name) LIKE %s OR lower(specification) LIKE %s OR lower(location) LIKE %s", [like] * 3, "name",
            lambda row: {"title": row["name"] + (", " + row["specification"] if row["specification"] else ""),
                         "sub": (row["location"] + " · " if row["location"] else "") + "%s %s in stock" % (inches(row["current_qty"]), row["unit"]),
                         "url": url_for("inventory.index", q=row["name"])})))
    if role == "owner":
        groups.append(("Tailors", *find(
            "tailor_id, full_name, is_active", "FROM tailors WHERE lower(full_name) LIKE %s", [like], "full_name",
            lambda row: {"title": row["full_name"], "sub": "Active" if row["is_active"] else "Inactive",
                         "url": url_for("tailors.index", q=row["full_name"], status="All")})))

    response = jsonify(short=False, groups=[{"label": label, "total": total, "items": items} for label, total, items in groups if items])
    response.headers["Cache-Control"] = "no-store"
    return response
