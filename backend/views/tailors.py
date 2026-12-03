"""Manage Tailors (Owner only): add, edit, deactivate and reactivate tailors.
A tailor is never deleted, so old orders keep the name of the tailor who made them."""
import psycopg
from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for

from db import commit, execute, query_all, query_one, rollback
from rules import check_tailor, clean_text, format_mobile, like_pattern
from security import roles_required

bp = Blueprint("tailors", __name__)


def free_accounts(tailor_id=0):
    """Active tailor-role login accounts that are not linked to a different tailor yet."""
    return query_all(
        """SELECT u.user_id, u.full_name, u.username FROM users u
           WHERE u.role = 'tailor' AND u.is_active
             AND NOT EXISTS (SELECT 1 FROM tailors t WHERE t.user_id = u.user_id AND t.tailor_id <> %s)
           ORDER BY u.full_name""", (tailor_id,))


@bp.route("/tailors")
@roles_required("owner")
def index():
    q = clean_text(request.args.get("q"))
    status = request.args.get("status", "All")
    where, params = ["true"], []
    if status == "Active":
        where.append("t.is_active")
    elif status == "Inactive":
        where.append("NOT t.is_active")
    else:
        status = "All"
    if q:
        digits = "".join(ch for ch in q if ch.isdigit())
        id_text = q.lower().removeprefix("t-").lstrip("0")
        where.append("(lower(t.full_name) LIKE %s OR t.tailor_id = %s" + (" OR t.contact LIKE %s" if digits else "") + ")")
        params += [like_pattern(q), int(id_text) if id_text.isdigit() and len(id_text) < 9 else 0] + (["%" + digits + "%"] if digits else [])
    tailors = query_all(
        """SELECT t.tailor_id, t.full_name, t.contact, t.is_active, t.user_id, u.username,
                  (SELECT count(*) FROM orders o WHERE o.tailor_id = t.tailor_id AND o.stage <> 'claimed') AS open_orders
           FROM tailors t LEFT JOIN users u ON u.user_id = t.user_id
           WHERE """ + " AND ".join(where) + " ORDER BY t.is_active DESC, t.full_name", params)
    counts = query_one("SELECT count(*) AS total, count(*) FILTER (WHERE is_active) AS active FROM tailors")
    return render_template("tailors.html", tailors=tailors, q=q, status=status, counts=counts, accounts=query_all("SELECT user_id, full_name, username FROM users WHERE role = 'tailor' AND is_active ORDER BY full_name"),
                           format_mobile=format_mobile)


def save_tailor(tailor_id):
    """Add (tailor_id = None) or edit one tailor. Returns the JSON answer for the pop-up."""
    clean, errors = check_tailor(request.form)
    if not errors:
        same = query_one("SELECT 1 AS yes FROM tailors WHERE lower(full_name) = lower(%s) AND tailor_id <> %s", (clean["name"], tailor_id or 0))
        if same:
            errors["name"] = "A tailor with this name already exists."
        if clean["contact"] and query_one("SELECT 1 AS yes FROM tailors WHERE contact = %s AND tailor_id <> %s", (clean["contact"], tailor_id or 0)):
            errors["contact"] = "This contact number already belongs to another tailor."
        if clean["user_id"] is not None and not any(a["user_id"] == clean["user_id"] for a in free_accounts(tailor_id or 0)):
            errors["user_id"] = "That login account is not available."
    if errors:
        return jsonify(ok=False, errors=errors), 422
    try:
        if tailor_id is None:
            execute("INSERT INTO tailors (full_name, contact, user_id) VALUES (%s, %s, %s)", (clean["name"], clean["contact"], clean["user_id"]))
            flash("Tailor added.")
        else:
            execute("UPDATE tailors SET full_name = %s, contact = %s, user_id = %s WHERE tailor_id = %s",
                    (clean["name"], clean["contact"], clean["user_id"], tailor_id))
            flash("Tailor updated.")
        commit()
    except psycopg.errors.UniqueViolation:
        rollback()
        return jsonify(ok=False, errors={"user_id": "That login account is already linked to another tailor."}), 422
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
    """Deactivate or reactivate. Only the status changes; the tailor's orders keep their name."""
    tailor = query_one("SELECT full_name FROM tailors WHERE tailor_id = %s", (tailor_id,))
    if tailor is None:
        abort(404, "We could not find that tailor.")
    active = request.form.get("active") == "yes"
    execute("UPDATE tailors SET is_active = %s WHERE tailor_id = %s", (active, tailor_id))
    commit()
    flash("%s is now %s." % (tailor["full_name"], "Active" if active else "Inactive"))
    return redirect(url_for("tailors.index"))
