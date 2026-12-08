"""Inventory: materials, restocking, adjustments and the stock history. Every change locks the item row, updates the
quantity and writes a stock log row in the SAME transaction, so a quantity and its history can never disagree."""
from flask import Blueprint, g, jsonify, render_template, request

from db import commit, execute, query_all, query_one
from helpers import stock_status
from rules import (ADJUST_REASONS, MATERIAL_CATEGORIES, MAX_STOCK, UNITS, WHOLE_NUMBER_UNITS, check_material, clean_text, like_pattern,
                   parse_id, parse_quantity)
from security import roles_required

bp = Blueprint("inventory", __name__)


def save_change(item, new_quantity, action, reason):
    """Set the new quantity and add the matching stock log row, in one transaction."""
    execute("UPDATE inventory_items SET current_qty = %s, last_updated = now() WHERE item_id = %s", (new_quantity, item["item_id"]))
    execute("INSERT INTO stock_logs (item_id, user_id, action_type, quantity_changed, reason) VALUES (%s, %s, %s, %s, %s)",
            (item["item_id"], g.user["user_id"], action, new_quantity - item["current_qty"], reason))
    commit()
    return jsonify(ok=True)


def locked_item(item_id):
    """The item row, locked until the request ends, so two people cannot change it at the same moment."""
    return query_one("SELECT * FROM inventory_items WHERE item_id = %s FOR UPDATE", (item_id,))


def with_note(text):
    note = clean_text(request.form.get("note"))[:200]
    return text + (": " + note if note else "")


@bp.route("/inventory")
@roles_required("owner", "staff")
def index():
    q = clean_text(request.args.get("q"))
    category = request.args.get("category") if request.args.get("category") in MATERIAL_CATEGORIES else "All"
    low_only = request.args.get("low") == "1"
    history_item = parse_id(request.args.get("item"))
    where, params = ["true"], []
    if category != "All":
        where.append("category = %s")
        params.append(category)
    if q:
        where.append("(lower(name) LIKE %s OR lower(specification) LIKE %s OR lower(location) LIKE %s)")
        params += [like_pattern(q)] * 3
    if low_only:
        where.append("current_qty <= min_threshold")      # Low Stock and Out of Stock
    items = query_all("SELECT * FROM inventory_items WHERE " + " AND ".join(where) + " ORDER BY item_id DESC", params)
    for item in items:
        item["status"] = stock_status(item["current_qty"], item["min_threshold"])

    counts = {row["category"]: row["n"] for row in query_all("SELECT category, count(*) AS n FROM inventory_items GROUP BY category")}
    history = query_all(
        """SELECT l.*, i.name AS item_name, i.unit, u.full_name AS user_name
           FROM stock_logs l JOIN inventory_items i ON i.item_id = l.item_id JOIN users u ON u.user_id = l.user_id
           WHERE l.item_id = %s OR %s::int IS NULL ORDER BY l.logged_at DESC, l.log_id DESC LIMIT 25""", (history_item, history_item))
    return render_template(
        "inventory.html", items=items, q=q, category=category, low_only=low_only, history=history, history_item=history_item,
        low_count=query_one("SELECT count(*) AS n FROM inventory_items WHERE current_qty <= min_threshold")["n"],
        counts=counts, total=sum(counts.values()), categories=MATERIAL_CATEGORIES, units=UNITS, whole_units=WHOLE_NUMBER_UNITS,
        reasons=ADJUST_REASONS)


@bp.route("/inventory/new", methods=["POST"])
@roles_required("owner", "staff")
def add():
    clean, errors = check_material(request.form)
    if not errors and query_one("SELECT 1 AS yes FROM inventory_items WHERE lower(name) = lower(%s) AND lower(specification) = lower(%s)",
                                (clean["name"], clean["specification"])):
        errors["name"] = "This material is already in the list. Use Restock or Adjust instead."
    if errors:
        return jsonify(ok=False, errors=errors), 422
    item = query_one("""INSERT INTO inventory_items (name, specification, category, location, current_qty, min_threshold, unit)
                        VALUES (%s, %s, %s, %s, 0, %s, %s) RETURNING *""",
                     (clean["name"], clean["specification"], clean["category"], clean["location"], clean["minimum"], clean["unit"]))
    # The opening stock becomes the first history entry.
    return save_change(item, clean["quantity"], "initial", "Opening stock when the material was added")


@bp.route("/inventory/<int:item_id>/restock", methods=["POST"])
@roles_required("owner", "staff")
def restock(item_id):
    item = locked_item(item_id)
    if item is None:
        return jsonify(ok=False, message="That material no longer exists."), 404
    amount, problem = parse_quantity(request.form.get("amount"), item["unit"])
    if problem is None and amount <= 0:
        problem = "Enter an amount more than zero."
    elif problem is None and item["current_qty"] + amount > MAX_STOCK:
        problem = "Stock cannot go above 100,000."
    if problem:
        return jsonify(ok=False, errors={"amount": problem}), 422
    return save_change(item, item["current_qty"] + amount, "restock", with_note("Restocked"))


@bp.route("/inventory/<int:item_id>/adjust", methods=["POST"])
@roles_required("owner", "staff")
def adjust(item_id):
    """Set the quantity to what is really on the shelf. The reason must fit the direction (up or down)."""
    item = locked_item(item_id)
    if item is None:
        return jsonify(ok=False, message="That material no longer exists."), 404
    errors = {}
    new_quantity, problem = parse_quantity(request.form.get("new_quantity"), item["unit"])
    reason = request.form.get("reason", "")
    if problem:
        errors["new_quantity"] = problem
    elif new_quantity == item["current_qty"]:
        errors["new_quantity"] = "That is the same as the current stock. Nothing to adjust."
    elif new_quantity > item["current_qty"] and reason not in ADJUST_REASONS["increase"]:
        errors["reason"] = "Choose a reason for increasing stock."
    elif new_quantity < item["current_qty"] and reason not in ADJUST_REASONS["decrease"]:
        errors["reason"] = "Choose a reason for decreasing stock."
    if reason == "Other" and not clean_text(request.form.get("note")):
        errors["note"] = "Explain the reason."
    if errors:
        return jsonify(ok=False, errors=errors), 422
    return save_change(item, new_quantity, "adjust", with_note(reason))
