"""Sign-in state, role permissions and CSRF protection."""
import functools
import hmac
import secrets

from flask import abort, g, redirect, request, session, url_for

from db import query_one

ALL_ROLES = ("owner", "staff", "tailor")


def load_logged_in_user():
    """Runs before every request. The account is read again each time, so a deactivated account loses access at once.
    A tailor login only gets a tailor_id while it is linked to an ACTIVE tailor."""
    g.user = None
    if "user_id" in session:
        g.user = query_one(
            """SELECT u.user_id, u.username, u.full_name, u.role, t.tailor_id
               FROM users u LEFT JOIN tailors t ON t.user_id = u.user_id AND t.is_active AND u.role = 'tailor'
               WHERE u.user_id = %s AND u.is_active""", (session["user_id"],))
        if g.user is None:
            session.clear()
    if g.user is None and request.headers.get("HX-Request"):
        return to_login()      # an expired session must reload the whole page, not put the sign-in form inside a page


def to_login():
    """Send a visitor who is not signed in to the sign-in page (and back to this page afterwards, for a GET).
    An HTMX request would follow a redirect and swap the sign-in form into the page, so it gets an HX-Redirect header instead."""
    url = url_for("auth.login", next=request.full_path.rstrip("?") if request.method == "GET" else None)
    if request.headers.get("HX-Request"):
        return "", 204, {"HX-Redirect": url}
    return redirect(url)


def csrf_token():
    """A secret token for this browser session. Every form that changes data must send it back."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


def check_csrf():
    """Runs before every request. A POST without the session's token was not sent by our own pages, so it is refused."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    expected = session.get("csrf_token")
    sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
    if not expected or not hmac.compare_digest(sent, expected):
        abort(400, "Your page expired. Go back, refresh it and try again.")


def safe_next_url(url):
    """Allow only a path on this site, so a sign-in link cannot send people to another website."""
    if url and url.startswith("/") and not url.startswith("//") and "\\" not in url:
        return url
    return None


def roles_required(*allowed_roles):
    """Page decorator, for example @roles_required("owner", "staff").
    Visitors who are not signed in go to the sign-in page; other roles get 403."""
    def decorator(view):
        @functools.wraps(view)
        def wrapped_view(*args, **kwargs):
            if g.user is None:
                return to_login()
            if g.user["role"] not in allowed_roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped_view
    return decorator
