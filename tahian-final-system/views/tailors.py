"""Manage Tailors (Owner only). A tailor is never deleted, so old orders keep the name of the tailor who made them."""
import psycopg
from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for

from db import commit, execute, query_all, query_one, rollback
from rules import check_tailor, clean_text, like_pattern, parse_id
from security import roles_required

bp = Blueprint("tailors", __name__)


@bp.route("/tailors")
@roles_required("owner")
def index():
    q = clean_text(request.args.get("q"))
    status = request.args.get("status") if request.args.get("status") in ("Active", "Inactive") else "All"
    where, params = ["true"], []
    if status != "All":
        where.append("t.is_active = %s")
        params.append(status == "Active")
    if q:
        digits = "".join(ch for ch in q if ch.isdigit())
        where.append("(lower(t.full_name) LIKE %s OR t.tailor_id = %s OR (%s <> '' AND t.contact LIKE %s))")
        params += [like_pattern(q), parse_id(q.lower().removeprefix("t-")) or 0, digits, "%" + digits + "%"]
    tailors = query_all(
        """SELECT t.tailor_id, t.full_name, t.contact, t.is_active, t.user_id, u.username,
                  (SELECT count(*) FROM orders o WHERE o.tailor_id = t.tailor_id AND o.stage <> 'claimed') AS open_orders
           FROM tailors t LEFT JOIN users u ON u.user_id = t.user_id
           WHERE """ + " AND ".join(where) + " ORDER BY t.is_active DESC, t.full_name", params)
    counts = query_one("SELECT count(*) AS total, count(*) FILTER (WHERE is_active) AS active FROM tailors")
    accounts = query_all("SELECT user_id, full_name, username FROM users WHERE role = 'tailor' AND is_active ORDER BY full_name")
    return render_template("tailors.html", tailors=tailors, q=q, status=status, counts=counts, accounts=accounts)


def save_tailor(tailor_id):
    """Add (tailor_id = None) or edit a tailor. Answers with JSON for the pop-up."""
    clean, errors = check_tailor(request.form)
    other = tailor_id or 0
    if not errors:
        if query_one("SELECT 1 AS yes FROM tailors WHERE lower(full_name) = lower(%s) AND tailor_id <> %s", (clean["name"], other)):
            errors["name"] = "A tailor with this name already exists."
        if clean["contact"] and query_one("SELECT 1 AS yes FROM tailors WHERE contact = %s AND tailor_id <> %s", (clean["contact"], other)):
            errors["contact"] = "This contact number already belongs to another tailor."
        # The login must be an active tailor account that no other tailor uses.
        if clean["user_id"] is not None and not query_one(
                """SELECT 1 AS yes FROM users u WHERE u.user_id = %s AND u.role = 'tailor' AND u.is_active
                   AND NOT EXISTS (SELECT 1 FROM tailors t WHERE t.user_id = u.user_id AND t.tailor_id <> %s)""", (clean["user_id"], other)):
            errors["user_id"] = "That login account is not available."
    if errors:
        return jsonify(ok=False, errors=errors), 422
    try:
        if tailor_id is None:
            execute("INSERT INTO tailors (full_name, contact, user_id) VALUES (%s, %s, %s)", (clean["name"], clean["contact"], clean["user_id"]))
        else:
            execute("UPDATE tailors SET full_name = %s, contact = %s, user_id = %s WHERE tailor_id = %s",
                    (clean["name"], clean["contact"], clean["user_id"], tailor_id))
        commit()
    except psycopg.errors.UniqueViolation:
        rollback()
        return jsonify(ok=False, errors={"user_id": "That login account is already linked to another tailor."}), 422
    flash("Tailor added." if tailor_id is None else "Tailor updated.")
    return jsonify(ok=True, redirect=url_for("tailors.index"))


@bp.route("/tailors/new", methods=["POST"])
@roles_required("owner")
def add():
    return save_tailor(None)


@bp.route("/tailors/<int:tailor_id>/edit", methods=["POST"])
@roles_required("owner")
def edit(tailor_id):
    if query_one("SELECT 1 AS yes FROM tailors WHERE tailor_id = %s", (tailor_id,)) is None:
        abort(404, "We could not find that tailor.")
    return save_tailor(tailor_id)


@bp.route("/tailors/<int:tailor_id>/status", methods=["POST"])
@roles_required("owner")
def status(tailor_id):
    """Deactivate or reactivate. The tailor's orders keep their name."""
    tailor = query_one("SELECT full_name FROM tailors WHERE tailor_id = %s", (tailor_id,))
    if tailor is None:
        abort(404, "We could not find that tailor.")
    active = request.form.get("active") == "yes"
    execute("UPDATE tailors SET is_active = %s WHERE tailor_id = %s", (active, tailor_id))
    commit()
    flash("%s is now %s." % (tailor["full_name"], "Active" if active else "Inactive"))
    return redirect(url_for("tailors.index"))
