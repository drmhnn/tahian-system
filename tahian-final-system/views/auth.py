"""Sign in and sign out."""
import time

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import query_one
from helpers import home_endpoint_for
from security import safe_next_url

bp = Blueprint("auth", __name__)

# An unknown username is checked against this hash too, so it takes as long as a real one (no hint which usernames exist).
DUMMY_HASH = generate_password_hash("not-a-real-password", method="pbkdf2:sha256")
# Brute-force protection: 5 wrong passwords lock that username for 15 minutes (kept in memory, reset on restart).
MAX_FAILURES = 5
LOCK_SECONDS = 15 * 60
failed_logins = {}   # username -> [failures, time of the last failure]


def is_locked(username):
    failures, last_time = failed_logins.get(username, [0, 0])
    if time.time() - last_time > LOCK_SECONDS:
        failed_logins.pop(username, None)
        return False
    return failures >= MAX_FAILURES


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for(home_endpoint_for(g.user["role"])))
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        user = query_one("SELECT user_id, password_hash, role FROM users WHERE username = %s AND is_active", (username,))
        password_ok = check_password_hash(user["password_hash"] if user else DUMMY_HASH, request.form.get("password", ""))
        if is_locked(username):
            flash("Too many failed attempts. Please wait 15 minutes and try again.")
        elif user and password_ok:
            failed_logins.pop(username, None)
            session.clear()                  # a fresh session, so an earlier one cannot be reused
            session["user_id"] = user["user_id"]
            session.permanent = True
            return redirect(safe_next_url(request.args.get("next")) or url_for(home_endpoint_for(user["role"])))
        else:
            failed_logins[username] = [failed_logins.get(username, [0, 0])[0] + 1, time.time()]
            flash("Username or password is incorrect.")
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])     # POST with the CSRF token, so a link on another site cannot sign anyone out
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
