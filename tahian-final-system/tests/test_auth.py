"""Login, logout, sessions, CSRF and role permissions."""
import pytest
from werkzeug.security import generate_password_hash

from conftest import DEMO_PASSWORD, get_csrf, login
from views import auth


def test_login_page_opens_and_has_csrf_token(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert b'name="csrf_token"' in response.data


def test_visitor_is_sent_to_login(client):
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_post_without_csrf_token_is_rejected(client):
    client.get("/login")
    response = client.post("/login", data={"username": "demo_owner", "password": DEMO_PASSWORD})
    assert response.status_code == 400


def test_wrong_csrf_token_is_rejected(client):
    client.get("/login")
    response = client.post("/login", data={"username": "demo_owner", "password": DEMO_PASSWORD, "csrf_token": "wrong"})
    assert response.status_code == 400


def test_wrong_password_and_unknown_user_give_the_same_message(client):
    bad_password = login(client, "demo_owner", "not-the-password")
    unknown_user = login(client, "nobody_here", "whatever")
    assert b"Username or password is incorrect." in bad_password.data
    assert b"Username or password is incorrect." in unknown_user.data
    assert client.get("/").status_code == 302  # still signed out


@pytest.mark.parametrize("username, role_page", [
    ("demo_owner", "/"),
    ("demo_staff", "/"),
    ("demo_tailor", "/my-work"),
])
def test_successful_login_goes_to_the_role_home_page(client, username, role_page):
    response = login(client, username)
    assert response.status_code == 302
    assert response.headers["Location"].endswith(role_page)


def test_username_is_not_case_sensitive_but_password_is(client):
    assert login(client, "  DEMO_OWNER ").status_code == 302
    client.post("/logout", data={"csrf_token": get_csrf(client, "/")})
    assert b"incorrect" in login(client, "demo_owner", DEMO_PASSWORD.lower()).data


def test_login_cannot_redirect_to_another_site(client):
    token = get_csrf(client)
    response = client.post("/login?next=//evil.example/steal",
                           data={"username": "demo_owner", "password": DEMO_PASSWORD, "csrf_token": token})
    assert response.status_code == 302
    assert "evil.example" not in response.headers["Location"]


def test_login_returns_to_the_page_that_was_requested(client):
    token = get_csrf(client)
    response = client.post("/login?next=/reports",
                           data={"username": "demo_owner", "password": DEMO_PASSWORD, "csrf_token": token})
    assert response.headers["Location"].endswith("/reports")


def test_session_cookie_is_httponly_and_samesite(client):
    response = login(client, "demo_owner")
    cookie = response.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_password_is_not_stored_in_the_cookie(client):
    response = login(client, "demo_owner")
    assert DEMO_PASSWORD not in response.headers.get("Set-Cookie", "")


def test_session_changes_after_login(client):
    """The CSRF token from before login must not survive login (session fixation)."""
    before = get_csrf(client)
    login(client, "demo_owner")
    with client.session_transaction() as session:
        assert session.get("csrf_token") != before


def test_logout_needs_post_and_csrf(client):
    login(client, "demo_owner")
    assert client.get("/logout").status_code == 405
    assert client.post("/logout").status_code == 400
    assert client.get("/").status_code == 200  # still signed in


def test_logout_ends_the_session(client):
    login(client, "demo_owner")
    token = get_csrf(client, "/")
    response = client.post("/logout", data={"csrf_token": token})
    assert response.status_code == 302
    assert client.get("/").status_code == 302


def test_private_pages_are_not_cached(client):
    login(client, "demo_owner")
    assert client.get("/").headers["Cache-Control"] == "no-store"


def test_security_headers(client):
    headers = client.get("/login").headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"


def test_five_wrong_passwords_lock_the_account_for_a_while(client):
    for _ in range(auth.MAX_FAILURES):
        login(client, "demo_staff", "wrong-password")
    response = login(client, "demo_staff", DEMO_PASSWORD)  # even the right password is refused
    assert b"Too many failed attempts" in response.data


OWNER_ONLY = ["/reports", "/tailors"]
OWNER_AND_STAFF = ["/", "/orders", "/production", "/customers", "/inventory"]


@pytest.mark.parametrize("url", OWNER_ONLY + OWNER_AND_STAFF)
def test_owner_can_open_management_pages(client, url):
    login(client, "demo_owner")
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("url", OWNER_AND_STAFF)
def test_staff_can_open_staff_pages(client, url):
    login(client, "demo_staff")
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("url", OWNER_ONLY)
def test_staff_cannot_open_owner_only_pages(client, url):
    login(client, "demo_staff")
    assert client.get(url).status_code == 403


@pytest.mark.parametrize("url", ["/orders", "/production", "/customers", "/inventory", "/reports", "/tailors"])
def test_tailor_cannot_open_management_pages(client, url):
    login(client, "demo_tailor")
    assert client.get(url).status_code == 403


def test_owner_and_staff_cannot_open_the_tailor_workspace(client):
    login(client, "demo_staff")
    assert client.get("/my-work").status_code == 403


def test_sidebar_shows_only_links_for_the_role(client):
    login(client, "demo_staff")
    page = client.get("/").data
    assert b"Reports" not in page and b"Manage Tailors" not in page
    assert b"Production Kanban" in page
    client.post("/logout", data={"csrf_token": get_csrf(client, "/")})
    login(client, "demo_tailor")
    page = client.get("/my-work").data
    assert b"Customers" not in page and b"Inventory" not in page


def test_tailor_visiting_home_is_sent_to_my_work(client):
    login(client, "demo_tailor")
    response = client.get("/")
    assert response.status_code == 302 and response.headers["Location"].endswith("/my-work")


def test_error_page_does_not_show_technical_details(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert b"Traceback" not in response.data


def test_deactivated_account_cannot_login_and_loses_an_open_session(app, client, db_connection):
    db_connection.execute(
        "INSERT INTO users (username, password_hash, full_name, role) VALUES (%s, %s, %s, %s)",
        ("test_tmp_user", generate_password_hash("Temporary-pass-1", method="pbkdf2:sha256"), "Temp User", "staff"))
    db_connection.commit()
    try:
        assert login(client, "test_tmp_user", "Temporary-pass-1").status_code == 302
        assert client.get("/").status_code == 200

        db_connection.execute("UPDATE users SET is_active = false WHERE username = %s", ("test_tmp_user",))
        db_connection.commit()
        assert client.get("/").status_code == 302  # open session is cut off at once
        assert b"incorrect" in login(client, "test_tmp_user", "Temporary-pass-1").data
    finally:
        db_connection.execute("DELETE FROM users WHERE username = %s", ("test_tmp_user",))
        db_connection.commit()


def test_signed_out_htmx_request_is_told_to_open_the_sign_in_page(client):
    response = client.get("/orders", headers={"HX-Request": "true"})
    assert response.status_code == 204
    assert response.headers["HX-Redirect"].startswith("/login")
    assert response.get_data() == b""


def test_signed_in_pages_are_boosted_and_the_download_link_is_not(client):
    login(client, "demo_owner")
    page = client.get("/dashboard").get_data(as_text=True)
    assert 'hx-boost="true"' in page and 'id="page"' in page and 'id="nav"' in page
    assert 'hx-boost="false"' in client.get("/reports").get_data(as_text=True)
