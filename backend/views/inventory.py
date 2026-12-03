"""Inventory: materials, restocking, adjustments and the stock history.
Every change locks the item row (SELECT ... FOR UPDATE), updates the quantity and writes a stock log
row in the SAME transaction, so the quantity and its history can never disagree."""
from flask import Blueprint, g, jsonify, render_template, request

from db import commit, execute, query_all, query_one, rollback
from helpers import stock_status
from rules import (ADJUST_REASONS, MATERIAL_CATEGORIES, UNITS, WHOLE_NUMBER_UNITS, check_material, clean_text, like_pattern,
                   parse_quantity)
from security import roles_required

bp = Blueprint("inventory", __name__)

HISTORY_ROWS = 25


def lock_item(item_id):
    """The item row, locked until this request ends (so two people cannot change it at the same moment)."""
    return query_one("SELECT * FROM inventory_items WHERE item_id = %s FOR UPDATE", (item_id,))


def write_change(item, new_quantity, action, reason):
    """Update the quantity and add the matching stock log row. The caller commits."""
    execute("UPDATE inventory_items SET current_qty = %s, last_updated = now() WHERE item_id = %s", (new_quantity, item["item_id"]))
    execute("""INSERT INTO stock_logs (item_id, user_id, action_type, quantity_changed, reason) VALUES (%s, %s, %s, %s, %s)""",
            (item["item_id"], g.user["user_id"], action, new_quantity - item["current_qty"], reason))


@bp.route("/inventory")
@roles_required("owner", "staff")
def index():
    q = clean_text(request.args.get("q"))
    category = request.args.get("category", "All")
    low_only = request.args.get("low") == "1"
    history_item = request.args.get("item", "")

    where, params = ["true"], []
    if category in MATERIAL_CATEGORIES:
        where.append("category = %s")
        params.append(category)
    else:
        category = "All"
    if q:
        where.append("(lower(name) LIKE %s OR lower(specification) LIKE %s OR lower(location) LIKE %s)")
        params += [like_pattern(q)] * 3
    if low_only:
        where.append("current_qty <= min_threshold")      # covers Low Stock and Out of Stock
    # Newest material first (item_id grows with every new material, so it shows when the item was added).
    items = query_all("SELECT * FROM inventory_items WHERE " + " AND ".join(where) + " ORDER BY item_id DESC", params)
    for item in items:
        item["status"] = stock_status(item["current_qty"], item["min_threshold"])

    counts = {row["category"]: row["n"] for row in query_all("SELECT category, count(*) AS n FROM inventory_items GROUP BY category")}
    low_count = query_one("SELECT count(*) AS n FROM inventory_items WHERE current_qty <= min_threshold")["n"]

    # Stock history: the latest changes of everything, or of one item when its History button was used.
    history_sql = """SELECT l.*, i.name AS item_name, i.unit, u.full_name AS user_name
                     FROM stock_logs l JOIN inventory_items i ON i.item_id = l.item_id JOIN users u ON u.user_id = l.user_id"""
    if history_item.isdigit() and int(history_item) < 2_000_000_000:
        history = query_all(history_sql + " WHERE l.item_id = %s ORDER BY l.logged_at DESC, l.log_id DESC LIMIT %s", (int(history_item), HISTORY_ROWS))
    else:
        history_item = ""
        history = query_all(history_sql + " ORDER BY l.logged_at DESC, l.log_id DESC LIMIT %s", (HISTORY_ROWS,))

    return render_template(
        "inventory.html", items=items, q=q, category=category, low_only=low_only, low_count=low_count, history=history,
        history_item=history_item, counts=counts, total=sum(counts.values()), categories=MATERIAL_CATEGORIES, units=UNITS,
        whole_units=WHOLE_NUMBER_UNITS, reasons=ADJUST_REASONS)


@bp.route("/inventory/new", methods=["POST"])
@roles_required("owner", "staff")
def add():
    clean, errors = check_material(request.form)
    if not errors and query_one("SELECT 1 AS yes FROM inventory_items WHERE lower(name) = lower(%s) AND lower(specification) = lower(%s)",
                                (clean["name"], clean["specification"])):
        errors["name"] = "This material is already in the list. Use Restock or Adjust instead."
    if errors:
        return jsonify(ok=False, errors=errors), 422
    item = query_one(
        """INSERT INTO inventory_items (name, specification, category, location, current_qty, min_threshold, unit)
           VALUES (%s, %s, %s, %s, 0, %s, %s) RETURNING *""",
        (clean["name"], clean["specification"], clean["category"], clean["location"], clean["minimum"], clean["unit"]))
    # The starting stock is recorded as the first history entry (the quantity is set by the same helper as every other change).
    write_change(item, clean["quantity"], "initial", "Opening stock when the material was added")
    commit()
    return jsonify(ok=True)


@bp.route("/inventory/<int:item_id>/restock", methods=["POST"])
@roles_required("owner", "staff")
def restock(item_id):
    item = lock_item(item_id)
    if item is None:
        rollback()
        return jsonify(ok=False, errors={"form": "That material no longer exists."}), 404
    amount, problem = parse_quantity(request.form.get("amount"), item["unit"])
    if problem is None and amount <= 0:
        problem = "Enter an amount more than zero."
    if problem is None and item["current_qty"] + amount > 100000:
        problem = "Stock cannot go above 100,000."
    if problem:
        rollback()
        return jsonify(ok=False, errors={"amount": problem}), 422
    note = clean_text(request.form.get("note"))[:200]
    write_change(item, item["current_qty"] + amount, "restock", "Restocked" + (": " + note if note else ""))
    commit()
    return jsonify(ok=True)


@bp.route("/inventory/<int:item_id>/adjust", methods=["POST"])
@roles_required("owner", "staff")
def adjust(item_id):
    """Set the quantity to what is really on the shelf. A reason is required and must fit the direction (up or down)."""
    item = lock_item(item_id)
    if item is None:
        rollback()
        return jsonify(ok=False, errors={"form": "That material no longer exists."}), 404
    errors = {}
    new_quantity, problem = parse_quantity(request.form.get("new_quantity"), item["unit"])
    if problem:
        errors["new_quantity"] = problem
    elif new_quantity == item["current_qty"]:
        errors["new_quantity"] = "That is the same as the current stock. Nothing to adjust."
    reason = request.form.get("reason", "")
    if "new_quantity" not in errors:
        # The allowed reasons depend on whether the stock goes up or down.
        direction = "increase" if new_quantity > item["current_qty"] else "decrease"
        if reason not in ADJUST_REASONS[direction]:
            errors["reason"] = "Choose a reason for %s stock." % ("increasing" if direction == "increase" else "decreasing")
    note = clean_text(request.form.get("note"))[:200]
    if reason == "Other" and not note:
        errors["note"] = "Explain the reason."
    if errors:
        rollback()
        return jsonify(ok=False, errors=errors), 422
    write_change(item, new_quantity, "adjust", reason + (": " + note if note else ""))
    commit()
    return jsonify(ok=True)
