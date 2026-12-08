"""Global search (the box in the page header). It only reads data and answers with a short JSON list.
Owner: customers, orders, materials and tailors. Staff: customers, orders and materials.
Tailor: only the unfinished orders assigned to them. No prices or payments are ever returned."""
import re

from flask import Blueprint, g, jsonify, request, url_for

from db import query_all, query_one
from helpers import STAGE_LABELS, cust_id, format_mobile, inches
from rules import clean_text, like_pattern
from security import ALL_ROLES, roles_required
from views.customers import search_clause

bp = Blueprint("search", __name__)

PER_GROUP = 4


def find(select, source, params, order):
    """Up to PER_GROUP rows and the real total. `source` is the 'FROM ... WHERE ...' part with %s placeholders."""
    rows = query_all("SELECT " + select + " " + source + " ORDER BY " + order + " LIMIT %s", params + [PER_GROUP])
    total = query_one("SELECT count(*) AS n " + source, params)["n"]
    return rows, total


@bp.route("/search.json")
@roles_required(*ALL_ROLES)
def results():
    text = clean_text(request.args.get("q"))[:60]
    if len(text) < 2:
        return jsonify(short=True, groups=[])
    like = like_pattern(text)
    digits = re.sub(r"\D", "", text)                  # "ORD 1042" -> "1042"
    role = g.user["role"]
    groups = []

    if role in ("owner", "staff"):
        clause, params = search_clause(text)
        rows, total = find("c.customer_id, c.full_name, c.customer_type, c.mobile_number", "FROM customers c WHERE " + clause, params,
                           "c.full_name")
        items = [{"title": row["full_name"], "url": url_for("customers.profile", customer_id=row["customer_id"]),
                  "sub": " · ".join([cust_id(row["customer_id"]), row["customer_type"], format_mobile(row["mobile_number"])])}
                 for row in rows]
        groups.append(("Customers", total, items))

    if role == "tailor" and g.user["tailor_id"] is None:
        return jsonify(short=False, groups=[])
    source = ("FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
              "WHERE (o.order_id::text LIKE %s OR lower(c.full_name) LIKE %s OR lower(o.garment_type) LIKE %s)")
    params = ["%" + digits + "%" if digits else like, like, like]
    if role == "tailor":           # only their own unfinished orders, the ones on My Work
        source += " AND o.tailor_id = %s AND o.stage <> 'claimed'"
        params.append(g.user["tailor_id"])
    rows, total = find("o.order_id, o.garment_type, o.stage, c.full_name", source, params, "o.order_id DESC")
    items = []
    for row in rows:
        url = url_for("tailor_work.one_order", order_id=row["order_id"]) if role == "tailor" else url_for("orders.detail", order_id=row["order_id"])
        items.append({"title": "ORD %d · %s" % (row["order_id"], row["full_name"]),
                      "sub": row["garment_type"] + " · " + STAGE_LABELS[row["stage"]], "url": url})
    groups.append(("Orders", total, items))

    if role in ("owner", "staff"):
        rows, total = find("name, specification, location, current_qty, unit",
                           "FROM inventory_items WHERE lower(name) LIKE %s OR lower(specification) LIKE %s OR lower(location) LIKE %s",
                           [like] * 3, "name")
        items = [{"title": row["name"] + (", " + row["specification"] if row["specification"] else ""),
                  "sub": (row["location"] + " · " if row["location"] else "") + "%s %s in stock" % (inches(row["current_qty"]), row["unit"]),
                  "url": url_for("inventory.index", q=row["name"])} for row in rows]
        groups.append(("Materials", total, items))

    if role == "owner":
        rows, total = find("full_name, is_active", "FROM tailors WHERE lower(full_name) LIKE %s", [like], "full_name")
        items = [{"title": row["full_name"], "sub": "Active" if row["is_active"] else "Inactive",
                  "url": url_for("tailors.index", q=row["full_name"], status="All")} for row in rows]
        groups.append(("Tailors", total, items))

    return jsonify(short=False, groups=[{"label": label, "total": total, "items": items} for label, total, items in groups if items])
