"""Login checking, role permissions and CSRF protection.

CSRF (cross-site request forgery) protection: every form that changes data carries a
secret token that only our own pages know. A POST without the right token is rejected."""
import functools
import hmac
import secrets

from flask import abort, g, redirect, request, session, url_for

from db import query_one


def load_logged_in_user():
    """Runs before every request. Sets g.user to the signed-in account, or None.

    The account is re-read from the database every time, so an account that the owner
    deactivates loses access immediately instead of when the cookie expires."""
    g.user = None
    user_id = session.get("user_id")
    if user_id is None:
        return

    # A tailor account only counts if it is linked to an ACTIVE tailor roster entry.
    g.user = query_one(
        """SELECT u.user_id, u.username, u.full_name, u.role, t.tailor_id
           FROM users u
           LEFT JOIN tailors t ON t.user_id = u.user_id AND t.is_active AND u.role = 'tailor'
           WHERE u.user_id = %s AND u.is_active""",
        (user_id,),
    )
    if g.user is None:  # account removed or deactivated
        session.clear()


# ---------------------------------------------------------------- CSRF

def csrf_token():
    """The token for this browser session. Templates call this: {{ csrf_token() }}"""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


def check_csrf():
    """Runs before every request that could change data."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    expected = session.get("csrf_token")
    sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
    if not expected or not hmac.compare_digest(sent, expected):
        abort(400, "Your page expired. Go back, refresh it and try again.")


# ---------------------------------------------------------------- permissions

def safe_next_url(url):
    """Allow only a path inside this site, so a login link cannot send people elsewhere."""
    if url and url.startswith("/") and not url.startswith("//") and "\\" not in url:
        return url
    return None


def login_required(view):
    """Page decorator: send visitors who are not signed in to the login page."""
    @functools.wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)
    return wrapped_view


def roles_required(*allowed_roles):
    """Page decorator: only the listed roles may open the page, for example
    @roles_required("owner") or @roles_required("owner", "staff")."""
    def decorator(view):
        @functools.wraps(view)
        def wrapped_view(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
            if g.user["role"] not in allowed_roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped_view
    return decorator
