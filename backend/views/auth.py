"""Sign in and sign out."""
import time

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import query_one
from helpers import home_endpoint_for
from security import safe_next_url

bp = Blueprint("auth", __name__)

# Used to spend the same time on unknown usernames as on real ones.
DUMMY_HASH = generate_password_hash("not-a-real-password", method="pbkdf2:sha256")

# Simple brute-force protection: 5 wrong passwords lock that username for 15 minutes.
# This memory is per server process and resets when the server restarts.
MAX_FAILURES = 5
LOCK_SECONDS = 15 * 60
failed_logins = {}  # username -> [number of failures, time of the last failure]


def is_locked(username):
    record = failed_logins.get(username)
    if record is None:
        return False
    failures, last_time = record
    if time.time() - last_time > LOCK_SECONDS:
        del failed_logins[username]
        return False
    return failures >= MAX_FAILURES


def remember_failure(username):
    failures = failed_logins.get(username, [0, 0])[0]
    failed_logins[username] = [failures + 1, time.time()]


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for(home_endpoint_for(g.user["role"])))

    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        user = query_one(
            "SELECT user_id, password_hash, role FROM users WHERE username = %s AND is_active",
            (username,),
        )

        if is_locked(username):
            flash("Too many failed attempts. Please wait 15 minutes and try again.")
        else:
            # Always check a hash, even for an unknown username.
            hash_to_check = user["password_hash"] if user else DUMMY_HASH
            password_ok = check_password_hash(hash_to_check, password)
            if user and password_ok:
                failed_logins.pop(username, None)
                session.clear()  # drop the old session, so nobody can reuse an earlier one
                session["user_id"] = user["user_id"]
                session.permanent = True
                next_url = safe_next_url(request.args.get("next"))
                return redirect(next_url or url_for(home_endpoint_for(user["role"])))
            remember_failure(username)
            flash("Username or password is incorrect.")

    return render_template("login.html")


@bp.route("/logout", methods=["POST"])  # POST + CSRF token, so a link on another site cannot log us out
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
