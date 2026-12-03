"""Job-slip QR codes and what happens when one is scanned.
The QR code is only an address (APP_BASE_URL + /o/<order number>). Opening it never changes an order; the tailor presses a button (a POST with CSRF).
Tests that decode a real QR picture are browser checks, not part of this file."""
import pytest

import views.orders
from app import create_app
from conftest import csrf, login, post
from test_orders import make_customer, make_order, order_id_of
from test_sms import mark_ready, ready_order, row_dicts, stage
from test_production import move


@pytest.fixture()
def codes(monkeypatch):
    """Remember what text the slip asked the QR library to encode."""
    asked = []
    real = views.orders.qr_svg
    monkeypatch.setattr(views.orders, "qr_svg", lambda text: asked.append(text) or real(text))
    return asked


# ---------------------------------------------------------------- the code on the slip

def test_slip_has_a_real_qr_code_with_only_the_order_address(app, client, codes):
    app.config["APP_BASE_URL"] = "https://tahian.example.com"
    login(client, "demo_staff")
    html = client.get("/orders/1043/slip").data.decode()
    assert codes == ["https://tahian.example.com/o/1043"]                          # nothing but the address of this order
    assert '<svg class="segno"' in html and 'aria-label="QR code that opens order 1043"' in html
    assert "not available yet" not in html and "Scan to open ORD 1043" in html
    assert "APP_BASE_URL" not in html                                              # no warning for a real address


def test_the_address_comes_from_the_setting_never_from_the_host_header(app, client, codes):
    app.config["APP_BASE_URL"] = "http://192.168.1.20:5000"
    login(client, "demo_owner")
    client.get("/orders/1042/slip", headers={"X-Forwarded-Host": "evil.example.com", "X-Forwarded-Proto": "https"})
    assert codes == ["http://192.168.1.20:5000/o/1042"]
    source = open(views.orders.__file__).read()
    assert "host_url" not in source and "request.host" not in source and "url_root" not in source    # the Host header is never used


def test_a_local_address_gets_a_screen_only_warning(client, codes):
    login(client, "demo_owner")                                                     # the default is http://127.0.0.1:5000
    html = client.get("/orders/1043/slip").data.decode()
    assert codes == ["http://127.0.0.1:5000/o/1043"]
    assert "APP_BASE_URL in .env" in html and "print:hidden" in html.split("APP_BASE_URL in .env")[0].rsplit("<p", 1)[1]


def test_the_base_url_must_be_a_web_address():
    with pytest.raises(RuntimeError, match="APP_BASE_URL"):
        create_app({"TESTING": True, "SECRET_KEY": "x", "APP_BASE_URL": "192.168.1.20:5000"})


def test_slip_still_shows_the_order_facts_and_stays_staff_only(client):
    login(client, "demo_staff")
    html = client.get("/orders/1042/slip").data.decode()
    assert "ORD 1042" in html and "RUSH" in html and "School Uniform" in html and "Demo Tailor A" in html and "morsons-logo.png" in html
    post(client, "/logout")
    login(client, "demo_tailor")
    assert client.get("/orders/1042/slip").status_code == 403


# ---------------------------------------------------------------- scanning: sign-in and destination

def test_logged_out_scan_goes_to_login_and_comes_back_to_the_order(client):
    response = client.get("/o/1042")
    assert response.status_code == 302 and response.headers["Location"] == "/login?next=/o/1042"
    from conftest import get_csrf
    token = get_csrf(client)
    back = client.post("/login?next=/o/1042", data={"username": "demo_tailor", "password": "TahiAN-demo-2026!", "csrf_token": token})
    assert back.status_code == 302 and back.headers["Location"] == "/o/1042"
    assert client.get("/o/1042").headers["Location"] == "/my-work/1042"


def test_login_ignores_an_unsafe_destination(client):
    from conftest import get_csrf
    for bad in ("//evil.example.com/o/1", "https://evil.example.com", "/\\evil.example.com"):
        c = client.application.test_client()
        token = get_csrf(c)
        back = c.post("/login", query_string={"next": bad}, data={"username": "demo_tailor", "password": "TahiAN-demo-2026!", "csrf_token": token})
        assert back.headers["Location"] == "/my-work", bad


def test_owner_and_staff_land_on_order_details(client):
    for who in ("demo_owner", "demo_staff"):
        login(client, who)
        assert client.get("/o/1043").headers["Location"] == "/orders/1043"
        assert client.get("/o/999999", follow_redirects=True).status_code == 404
        post(client, "/logout")


# ---------------------------------------------------------------- tailors: only their own order, and nothing changes by looking

def test_opening_the_qr_page_changes_nothing(client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)
    post(client, "/logout")
    login(client, "demo_tailor")
    logs = lambda: db_connection.execute("SELECT count(*) FROM order_stage_logs").fetchone()[0]
    before = logs()
    for _ in range(3):                                                              # scanning twice, refreshing: still nothing
        page = client.get(f"/o/{oid}", follow_redirects=True)
    html = page.data.decode()
    assert page.status_code == 200 and f"ORD {oid}" in html and 'name="new_stage"' in html and "did not change the order" in html
    assert stage(db_connection, oid) == "in_progress" and logs() == before and row_dicts(db_connection, oid) == []


def test_the_button_is_the_explicit_confirmation_and_uses_the_normal_stage_route(client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)
    post(client, "/logout")
    login(client, "demo_tailor")
    html = client.get(f"/my-work/{oid}").data.decode()
    assert f'action="/orders/{oid}/stage"' in html and 'name="csrf_token"' in html and f'value="/my-work/{oid}"' in html
    # no token: refused and nothing changes
    refused = client.post(f"/orders/{oid}/stage", data={"new_stage": "ready", "expected_stage": "in_progress"})
    assert refused.status_code in (400, 403) and stage(db_connection, oid) == "in_progress"
    # with the token: the existing change_stage() runs once, writes the history and the pending SMS record
    request_id = "7f1d7e0a-2222-4222-8333-444455556666"
    done = post(client, f"/orders/{oid}/stage", {"new_stage": "ready", "expected_stage": "in_progress", "request_id": request_id, "next": f"/my-work/{oid}"}, follow_redirects=True)
    assert done.status_code == 200 and "On the pickup shelf" in done.data.decode()
    assert stage(db_connection, oid) == "ready" and [r["status"] for r in row_dicts(db_connection, oid)] == ["simulated"]


def test_duplicate_scan_confirmations_make_one_change_and_one_sms(client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)
    post(client, "/logout")
    login(client, "demo_tailor")
    same = {"new_stage": "ready", "expected_stage": "in_progress", "request_id": "7f1d7e0a-3333-4222-8333-444455556666"}
    post(client, f"/orders/{oid}/stage", same)
    post(client, f"/orders/{oid}/stage", same)                                      # double tap or resend
    post(client, f"/orders/{oid}/stage", dict(same, request_id="7f1d7e0a-4444-4222-8333-444455556666"))   # a second scan and tap later
    assert db_connection.execute("SELECT count(*) FROM order_stage_logs WHERE order_id = %s AND new_stage = 'ready'", (oid,)).fetchone()[0] == 1
    assert len(row_dicts(db_connection, oid)) == 1


def test_another_tailor_cannot_open_or_complete_the_order(client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)                                                       # assigned to Tailor A
    post(client, "/logout")
    login(client, "demo_tailor2")
    assert client.get(f"/o/{oid}", follow_redirects=True).status_code == 403
    assert client.get(f"/my-work/{oid}").status_code == 403
    assert b'name="new_stage"' not in client.get(f"/my-work/{oid}").data
    post(client, f"/orders/{oid}/stage", {"new_stage": "ready", "expected_stage": "in_progress"})
    assert stage(db_connection, oid) == "in_progress" and row_dicts(db_connection, oid) == []
    assert client.get("/my-work/999999").status_code == 403                         # a missing order gives the same answer


def test_an_old_printed_code_follows_the_current_assignment(client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)                                                       # slip printed for Tailor A
    post(client, f"/orders/{oid}/assign", {"tailor_id": "2"})                       # then given to Tailor B
    post(client, "/logout")
    login(client, "demo_tailor")
    assert client.get(f"/my-work/{oid}").status_code == 403                         # Tailor A is out
    assert post(client, f"/orders/{oid}/stage", {"new_stage": "ready", "expected_stage": "in_progress"}).status_code in (302, 403)
    assert stage(db_connection, oid) == "in_progress"
    post(client, "/logout")
    login(client, "demo_tailor2")
    assert b'name="new_stage"' in client.get(f"/my-work/{oid}").data           # Tailor B is in


def test_ready_and_claimed_orders_cannot_be_completed_again_through_the_code(client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)
    mark_ready(client, oid)                                                         # Ready: one SMS record
    post(client, "/logout")
    login(client, "demo_tailor")
    page = client.get(f"/my-work/{oid}").data.decode()
    assert "On the pickup shelf" in page and (b"name=\"new_stage\"" not in page.encode())
    post(client, f"/orders/{oid}/stage", {"new_stage": "ready", "expected_stage": "in_progress"})
    assert len(row_dicts(db_connection, oid)) == 1
    post(client, "/logout")
    login(client, "demo_owner")
    move(client, oid, "claimed", "ready", confirm_unpaid="yes")
    post(client, "/logout")
    login(client, "demo_tailor")
    assert client.get(f"/my-work/{oid}").status_code == 403                         # claimed: closed
    post(client, f"/orders/{oid}/stage", {"new_stage": "ready", "expected_stage": "claimed"})
    assert stage(db_connection, oid) == "claimed" and len(row_dicts(db_connection, oid)) == 1


def test_manual_workflow_still_works_without_any_qr(client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)
    post(client, "/logout")
    login(client, "demo_tailor")
    assert f"ORD {oid}" in client.get("/my-work").data.decode()                     # listed as before
    post(client, f"/orders/{oid}/stage", {"new_stage": "ready", "expected_stage": "in_progress", "next": "/my-work"})
    assert stage(db_connection, oid) == "ready"
