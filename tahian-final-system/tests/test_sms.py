"""Pickup SMS. Nothing here contacts a real SMS provider and nothing here proves real delivery.

Kinds of test in this file:
  - simulation tests: SMS_MODE is "simulation" (the default); urlopen is replaced by a function that fails the test if it is called
  - mocked-HTTP tests: SMS_MODE is "live" but urllib's urlopen is replaced by a fake answer (checks OUR code, not Semaphore)
Real SMS delivery can only be checked by hand with real credentials (docs/USER-GUIDE.md, "Testing live mode once")."""
import io
import json
import socket
import urllib.error
import urllib.parse

import pytest

import sms
from conftest import login, post
from test_orders import make_customer, make_order, order_id_of
from test_production import move


class FakeResponse:
    def __init__(self, status, body):
        self.status, self._body = status, body.encode() if isinstance(body, str) else body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


@pytest.fixture()
def no_provider(monkeypatch):
    """Simulation tests: any attempt to contact the provider is a test failure."""
    calls = []

    def forbidden(request, timeout=None):
        calls.append(request)
        raise AssertionError("The provider must not be contacted")
    monkeypatch.setattr(sms.urllib.request, "urlopen", forbidden)
    return calls


@pytest.fixture()
def live(app, monkeypatch):
    """Live mode with a fake provider. Set live.answer to a FakeResponse or an exception; live.requests lists what would have been sent."""
    app.config.update(SMS_MODE="live", SEMAPHORE_API_KEY="fake-key-for-tests", SMS_ALLOWED_RECIPIENTS=[], SEMAPHORE_SENDER_NAME="")

    class Live:
        answer = FakeResponse(200, json.dumps([{"message_id": 111, "status": "Pending"}]))
        requests = []

    def fake_urlopen(request, timeout=None):
        Live.requests.append((request, timeout))
        if isinstance(Live.answer, Exception):
            raise Live.answer
        return Live.answer
    Live.requests = []
    monkeypatch.setattr(sms.urllib.request, "urlopen", fake_urlopen)
    return Live


def http_error(code, body="rejected"):
    return urllib.error.HTTPError(sms.SEMAPHORE_URL, code, "x", {}, io.BytesIO(body.encode()))


def ready_order(client, mobile=None, **changes):
    """An In Progress order assigned to Tailor A, with a brand-new customer."""
    changes.setdefault("tailor_id", "1")
    return order_id_of(make_order(client, make_customer(client, mobile=mobile), **changes))


def mark_ready(client, oid, **extra):
    return move(client, oid, "ready", "in_progress", **extra)


def rows(db, oid):
    return db.execute(
        """SELECT n.* FROM notification_logs n JOIN order_stage_logs l ON l.log_id = n.stage_log_id
           WHERE l.order_id = %s ORDER BY n.notification_id""", (oid,)).fetchall()


COLUMNS = ["notification_id", "stage_log_id", "attempt_number", "status", "recipient", "provider_message_id", "error_message", "attempted_at",
           "updated_at", "message_text", "retryable"]


def row_dicts(db, oid):
    return [dict(zip(COLUMNS, r)) for r in db.execute(
        """SELECT n.notification_id, n.stage_log_id, n.attempt_number, n.status, n.recipient, n.provider_message_id, n.error_message,
                  n.attempted_at, n.updated_at, n.message_text, n.retryable
           FROM notification_logs n JOIN order_stage_logs l ON l.log_id = n.stage_log_id WHERE l.order_id = %s ORDER BY n.notification_id""", (oid,)).fetchall()]


def stage(db, oid):
    return db.execute("SELECT stage FROM orders WHERE order_id = %s", (oid,)).fetchone()[0]


def test_default_mode_is_simulation_and_example_env_has_no_secrets(app):
    assert app.config["SMS_MODE"] == "simulation"
    example = open("/".join([__file__.rsplit("/tests/", 1)[0], ".env.example"])).read()
    assert "SMS_MODE=simulation" in example and "SEMAPHORE_API_KEY=\n" in example


def test_ready_creates_one_simulated_record_and_never_calls_the_provider(client, clean_db, db_connection, no_provider):
    login(client, "demo_staff")
    oid = ready_order(client, mobile="09171230001", total_price="1000")
    assert row_dicts(db_connection, oid) == []                                    # creating an order sends nothing
    mark_ready(client, oid)
    found = row_dicts(db_connection, oid)
    assert len(found) == 1 and no_provider == []
    row = found[0]
    assert row["status"] == "simulated" and row["recipient"] == "09171230001" and row["provider_message_id"] is None and row["attempt_number"] == 1
    assert row["message_text"].startswith("Morsons HOME Industries: Hi Order Customer")
    assert "ORD %d is ready for pickup" % oid in row["message_text"]


def test_message_shows_balance_or_fully_paid_and_nothing_private(client, clean_db, db_connection, no_provider):
    login(client, "demo_owner")
    partial, paid = ready_order(client, total_price="1000"), ready_order(client, total_price="1000")
    post(client, f"/orders/{partial}/payments", {"amount": "400", "payment_method": "Cash"})
    post(client, f"/orders/{paid}/payments", {"amount": "1000", "payment_method": "GCash"})
    mark_ready(client, partial)
    mark_ready(client, paid)
    text_partial, text_paid = row_dicts(db_connection, partial)[0]["message_text"], row_dicts(db_connection, paid)[0]["message_text"]
    assert "Balance due: PHP 600.00." in text_partial and "fully paid" not in text_partial
    assert "fully paid" in text_paid and "Balance due" not in text_paid
    for text in (text_partial, text_paid):
        assert len(text) < 160 and "shoulder" not in text.lower() and "chest" not in text.lower() and "₱" not in text      # short, ASCII, no measurements


def test_shop_name_comes_from_the_setting(app, client, clean_db, db_connection, no_provider):
    app.config["SMS_SHOP_NAME"] = "Another Shop"
    login(client, "demo_owner")
    oid = ready_order(client)
    mark_ready(client, oid)
    assert row_dicts(db_connection, oid)[0]["message_text"].startswith("Another Shop: Hi ")


def test_only_a_committed_in_progress_to_ready_move_creates_an_sms(client, clean_db, db_connection, no_provider):
    login(client, "demo_owner")
    oid = ready_order(client, total_price="1000")
    count = lambda: len(row_dicts(db_connection, oid))
    # things that must NOT send: page views, refresh, payment, assignment, Rush, a stale or invalid move
    for url in (f"/orders/{oid}", f"/orders/{oid}", "/production", "/orders", f"/orders/{oid}/slip"):
        client.get(url)
    post(client, f"/orders/{oid}/payments", {"amount": "100", "payment_method": "Cash"})
    post(client, f"/orders/{oid}/assign", {"tailor_id": "2"})
    post(client, f"/orders/{oid}/rush", {"is_rush": "yes"})
    assert move(client, oid, "ready", "ready").status_code in (200, 302) and stage(db_connection, oid) == "in_progress"    # stale: refused
    assert move(client, oid, "claimed", "in_progress").status_code in (200, 302) and stage(db_connection, oid) == "in_progress"  # skipping a stage
    assert count() == 0
    mark_ready(client, oid)
    assert count() == 1
    client.get(f"/orders/{oid}")
    client.get("/production")
    post(client, f"/orders/{oid}/payments", {"amount": "100", "payment_method": "Cash"})
    assert count() == 1
    move(client, oid, "claimed", "ready", confirm_unpaid="yes")                    # claiming sends nothing
    assert stage(db_connection, oid) == "claimed" and count() == 1


def test_it_works_from_kanban_order_details_and_the_tailor_workspace(client, clean_db, db_connection, no_provider):
    login(client, "demo_owner")
    from_details, from_board, from_tailor = ready_order(client), ready_order(client), ready_order(client)
    # Kanban and Order Details post to the same address, with different "next" pages.
    post(client, f"/orders/{from_details}/stage", {"new_stage": "ready", "expected_stage": "in_progress", "next": f"/orders/{from_details}"})
    post(client, f"/orders/{from_board}/stage", {"new_stage": "ready", "expected_stage": "in_progress", "next": "/production"})
    post(client, "/logout")
    login(client, "demo_tailor")
    html = client.get("/my-work").data.decode()
    assert f"ORD {from_tailor}" in html
    post(client, f"/orders/{from_tailor}/stage", {"new_stage": "ready", "expected_stage": "in_progress", "next": "/my-work"})
    for oid in (from_details, from_board, from_tailor):
        assert stage(db_connection, oid) == "ready" and [r["status"] for r in row_dicts(db_connection, oid)] == ["simulated"]


def test_a_move_that_is_denied_sends_nothing(client, clean_db, db_connection, no_provider):
    login(client, "demo_owner")
    others = ready_order(client, tailor_id="2")
    post(client, "/logout")
    login(client, "demo_tailor")
    assert move(client, others, "ready", "in_progress").status_code in (302, 403) and stage(db_connection, others) == "in_progress"
    assert row_dicts(db_connection, others) == []


def test_double_click_repeat_request_and_refresh_send_once(client, clean_db, db_connection, no_provider):
    login(client, "demo_staff")
    oid = ready_order(client)
    same = "6f1d7e0a-1111-4222-8333-444455556666"
    mark_ready(client, oid, request_id=same)
    mark_ready(client, oid, request_id=same)                          # the same request sent twice (retry, double click)
    mark_ready(client, oid)                                           # a second click with a new id: the order is already Ready (stale)
    client.get(f"/orders/{oid}")
    assert len(row_dicts(db_connection, oid)) == 1 and db_connection.execute("SELECT count(*) FROM order_stage_logs WHERE order_id = %s AND new_stage = 'ready'", (oid,)).fetchone()[0] == 1


def test_two_staff_moving_at_once_send_once(client, clean_db, db_connection, no_provider):
    """The second request waits for the first (row lock) and then finds the order already Ready."""
    login(client, "demo_owner")
    oid = ready_order(client)
    from app import create_app
    other_app = create_app({"TESTING": True, "SECRET_KEY": "test-secret-key-not-for-real-use", "DEMO_DATE": "2026-10-28"})
    other = other_app.test_client()
    login(other, "demo_staff")
    import threading
    results = []
    def go(c):
        results.append(move(c, oid, "ready", "in_progress").status_code)
    threads = [threading.Thread(target=go, args=(c,)) for c in (client, other)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(row_dicts(db_connection, oid)) == 1


def test_moving_back_and_ready_again_does_not_text_again_and_app_restart_sends_nothing(client, clean_db, db_connection, no_provider):
    login(client, "demo_owner")
    oid = ready_order(client)
    mark_ready(client, oid)
    move(client, oid, "in_progress", "ready")                          # correction: moved back
    mark_ready(client, oid)                                            # and forward again
    assert stage(db_connection, oid) == "ready" and len(row_dicts(db_connection, oid)) == 1
    before = db_connection.execute("SELECT count(*) FROM notification_logs").fetchone()[0]
    from app import create_app                                         # "restart": a new app starts up
    create_app({"TESTING": True, "SECRET_KEY": "x", "DEMO_DATE": "2026-10-28"}).test_client().get("/login")
    assert db_connection.execute("SELECT count(*) FROM notification_logs").fetchone()[0] == before


def test_existing_ready_orders_are_never_texted_after_installing_sms(client, db_connection, no_provider):
    login(client, "demo_staff")
    client.get("/orders/1041")                                          # the Ready order of the demo data
    client.get("/production")
    assert db_connection.execute("SELECT count(*) FROM notification_logs n JOIN order_stage_logs l ON l.log_id = n.stage_log_id WHERE l.order_id = 1041").fetchone()[0] == 0
    assert "No pickup SMS was generated for this order." in client.get("/orders/1041").data.decode()


@pytest.mark.parametrize("text, expected", [("09171234567", "09171234567"), ("+63 917 123 4567", "09171234567"), ("639171234567", "09171234567"),
                                            ("0917-123-4567", "09171234567"), ("", None), (None, None), ("12345", None), ("0817123456", None), ("+639171234", None)])
def test_phone_number_normalising(text, expected):
    assert sms.normalize_mobile(text) == expected


def test_missing_number_is_recorded_as_failed_and_the_move_still_happens(client, clean_db, db_connection, no_provider, monkeypatch):
    login(client, "demo_staff")
    oid = ready_order(client)
    monkeypatch.setattr(sms, "normalize_mobile", lambda text: None)    # the database itself refuses a bad number, so pretend the customer has none
    mark_ready(client, oid)
    row = row_dicts(db_connection, oid)[0]
    assert stage(db_connection, oid) == "ready"
    assert row["status"] == "failed" and row["recipient"] is None and "no valid mobile number" in row["error_message"] and row["retryable"] is False
    assert "SMS failed" in client.get(f"/orders/{oid}").data.decode()


def test_live_request_matches_the_documented_api_and_is_recorded_as_accepted(live, client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client, mobile="09171230002")
    mark_ready(client, oid)
    (request, timeout), = live.requests
    fields = urllib.parse.parse_qs(request.data.decode())
    assert request.full_url == "https://api.semaphore.co/api/v4/messages" and request.get_method() == "POST" and timeout == 10
    assert fields["apikey"] == ["fake-key-for-tests"] and fields["number"] == ["09171230002"] and "sendername" not in fields
    assert fields["message"][0].startswith("Morsons HOME Industries: Hi ")
    row = row_dicts(db_connection, oid)[0]
    assert row["status"] == "accepted" and row["provider_message_id"] == "111" and row["error_message"] is None
    page = client.get(f"/orders/{oid}").data.decode()
    assert "SMS accepted by provider" in page and "does not confirm it reached the phone" in page and "delivered" not in page.lower().replace("not confirm", "")


def test_sender_name_is_sent_only_when_configured(app, live, client, clean_db):
    app.config["SEMAPHORE_SENDER_NAME"] = "MORSONS"
    login(client, "demo_owner")
    mark_ready(client, ready_order(client))
    assert urllib.parse.parse_qs(live.requests[0][0].data.decode())["sendername"] == ["MORSONS"]


def test_delivered_is_never_set_by_the_app(client, clean_db, db_connection, live):
    login(client, "demo_owner")
    oid = ready_order(client)
    live.answer = FakeResponse(200, json.dumps({"message_id": 5, "status": "Sent"}))     # "Sent" = handed to the network, not "delivered to the phone"
    mark_ready(client, oid)
    assert row_dicts(db_connection, oid)[0]["status"] == "accepted"
    assert db_connection.execute("SELECT count(*) FROM notification_logs WHERE status = 'delivered'").fetchone()[0] == 0


CASES = [   # what the provider does -> (status, retryable)
    (FakeResponse(200, "not json"), "unknown", False),
    (FakeResponse(200, json.dumps({"error": "x"})), "unknown", False),
    (FakeResponse(200, json.dumps([{"message_id": 9, "status": "Failed"}])), "failed", False),
    (http_error(429), "failed", True),
    (http_error(400, "bad number"), "failed", False),
    (http_error(401, "invalid apikey"), "failed", False),
    (http_error(500), "unknown", False),
    (urllib.error.URLError(ConnectionRefusedError("refused")), "failed", True),
    (urllib.error.URLError(socket.gaierror("no such host")), "failed", True),
    (socket.timeout("timed out"), "unknown", False),
    (urllib.error.URLError(socket.timeout("timed out")), "unknown", False),
    (ConnectionResetError("reset"), "unknown", False),
]


@pytest.mark.parametrize("answer, status, retryable", CASES)
def test_provider_problems_never_block_the_move_and_are_classified(answer, status, retryable, live, client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)
    live.answer = answer
    response = mark_ready(client, oid)
    assert stage(db_connection, oid) == "ready" and response.status_code in (200, 302)
    row = row_dicts(db_connection, oid)[0]
    assert (row["status"], row["retryable"]) == (status, retryable) and row["error_message"]
    assert "fake-key-for-tests" not in (row["error_message"] or "")
    assert len(live.requests) == 1                                      # one attempt only: no retry inside the request


def test_an_unexpected_crash_is_recorded_as_unknown_and_the_move_stays(live, client, clean_db, db_connection, monkeypatch):
    login(client, "demo_owner")
    oid = ready_order(client)
    monkeypatch.setattr(sms, "deliver", lambda recipient, text: 1 / 0)
    mark_ready(client, oid)
    assert stage(db_connection, oid) == "ready" and row_dicts(db_connection, oid)[0]["status"] == "unknown"


def test_live_mode_without_key_or_outside_the_allowed_list_sends_nothing(app, live, client, clean_db, db_connection):
    login(client, "demo_owner")
    app.config["SEMAPHORE_API_KEY"] = ""
    no_key = ready_order(client)
    mark_ready(client, no_key)
    app.config.update(SEMAPHORE_API_KEY="fake-key-for-tests", SMS_ALLOWED_RECIPIENTS=["09170000000"])
    blocked = ready_order(client, mobile="09171230003")
    mark_ready(client, blocked)
    assert "SEMAPHORE_API_KEY is empty" in row_dicts(db_connection, no_key)[0]["error_message"]
    assert "SMS_ALLOWED_RECIPIENTS" in row_dicts(db_connection, blocked)[0]["error_message"]
    assert live.requests == []


def test_live_mode_never_texts_a_fictional_demonstration_number(app, live, client, clean_db, db_connection):
    login(client, "demo_owner")
    fictional = ready_order(client, mobile="09001234567")           # 0900... = the made-up numbers of the demonstration data
    mark_ready(client, fictional)
    row = row_dicts(db_connection, fictional)[0]
    assert row["status"] == "failed" and "fictional demonstration" in row["error_message"] and row["retryable"] is False
    assert live.requests == []                                       # the provider was never contacted, even with a key and no allowed list


def test_automatic_retry_is_bounded_and_only_for_safe_failures(app, live, client, clean_db, db_connection):
    login(client, "demo_owner")
    safe, permanent, uncertain = ready_order(client), ready_order(client), ready_order(client)
    live.answer = http_error(429)
    mark_ready(client, safe)
    live.answer = http_error(400)
    mark_ready(client, permanent)
    live.answer = http_error(500)
    mark_ready(client, uncertain)
    live.requests.clear()
    live.answer = http_error(429)                                       # the provider keeps saying "too many requests"
    for _ in range(5):
        with app.app_context():
            sms.retry_safe_failures()
    assert [r["attempt_number"] for r in row_dicts(db_connection, safe)] == [1, 2, 3] and len(live.requests) == 2    # stops at SMS_MAX_ATTEMPTS = 3
    assert [r["status"] for r in row_dicts(db_connection, permanent)] == ["failed"] and [r["status"] for r in row_dicts(db_connection, uncertain)] == ["unknown"]


def test_automatic_retry_can_succeed_and_then_stops(app, live, client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)
    live.answer = urllib.error.URLError(ConnectionRefusedError("down"))
    mark_ready(client, oid)
    live.answer = FakeResponse(200, json.dumps([{"message_id": 77, "status": "Queued"}]))
    with app.app_context():
        assert sms.retry_safe_failures() == 1
        assert sms.retry_safe_failures() == 0
    assert [(r["attempt_number"], r["status"]) for r in row_dicts(db_connection, oid)] == [(1, "failed"), (2, "accepted")]


def test_manual_retry_is_for_owner_and_staff_only_and_keeps_history(live, client, clean_db, db_connection):
    login(client, "demo_staff")
    oid = ready_order(client)
    live.answer = http_error(400, "bad")
    mark_ready(client, oid)
    page = client.get(f"/orders/{oid}").data.decode()
    assert "SMS failed" in page and "Retry SMS" in page
    live.answer = FakeResponse(200, json.dumps([{"message_id": 8, "status": "Pending"}]))
    assert post(client, f"/orders/{oid}/sms/retry", follow_redirects=True).status_code == 200
    assert [(r["attempt_number"], r["status"]) for r in row_dicts(db_connection, oid)] == [(1, "failed"), (2, "accepted")]
    page = client.get(f"/orders/{oid}").data.decode()
    assert "SMS accepted by provider" in page and "Retry SMS" not in page
    count = len(live.requests)
    post(client, f"/orders/{oid}/sms/retry")                            # nothing left to retry: refused, nothing sent
    assert len(live.requests) == count and len(row_dicts(db_connection, oid)) == 2


def test_manual_retry_double_click_and_stale_pending(live, client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)
    live.answer = http_error(500)
    mark_ready(client, oid)                                             # unknown
    db_connection.execute("UPDATE notification_logs SET status = 'pending' WHERE notification_id = (SELECT max(notification_id) FROM notification_logs)")
    db_connection.commit()
    post(client, f"/orders/{oid}/sms/retry")                            # a fresh 'pending' is still being sent: no second text
    assert len(row_dicts(db_connection, oid)) == 1 and len(live.requests) == 1
    db_connection.execute("UPDATE notification_logs SET updated_at = now() - interval '10 minutes' WHERE status = 'pending'")
    db_connection.commit()
    assert "SMS result unknown" in client.get(f"/orders/{oid}").data.decode()          # an old pending row is shown as unknown
    live.answer = FakeResponse(200, json.dumps([{"message_id": 3, "status": "Pending"}]))
    post(client, f"/orders/{oid}/sms/retry")
    assert [(r["attempt_number"], r["status"]) for r in row_dicts(db_connection, oid)] == [(1, "unknown"), (2, "accepted")]


def test_simulated_notifications_have_no_retry(client, clean_db, db_connection, no_provider):
    login(client, "demo_owner")
    oid = ready_order(client)
    mark_ready(client, oid)
    page = client.get(f"/orders/{oid}").data.decode()
    assert "SMS simulated" in page and "No text message was sent." in page and "Retry SMS" not in page
    post(client, f"/orders/{oid}/sms/retry")
    assert len(row_dicts(db_connection, oid)) == 1


def test_tailors_cannot_see_or_retry_sms_and_see_no_customer_phone(client, clean_db, db_connection, no_provider):
    login(client, "demo_owner")
    oid = ready_order(client, mobile="09175550123")
    post(client, "/logout")
    login(client, "demo_tailor")
    mark_ready(client, oid)
    assert len(row_dicts(db_connection, oid)) == 1
    assert client.get(f"/orders/{oid}").status_code == 403
    assert post(client, f"/orders/{oid}/sms/retry").status_code == 403
    work = client.get("/my-work").data.decode()
    assert "SMS" not in work and "09175550123" not in work and "0917 555 0123" not in work
    assert "message_text" not in client.get("/search.json?q=ORD").data.decode()
    post(client, "/logout")
    assert post(client, f"/orders/{oid}/sms/retry").status_code in (302, 401, 403)


def test_staff_and_owner_see_the_status_on_order_details(client, clean_db, no_provider):
    login(client, "demo_owner")
    oid = ready_order(client)
    mark_ready(client, oid)
    post(client, "/logout")
    login(client, "demo_staff")
    assert "SMS simulated" in client.get(f"/orders/{oid}").data.decode()


def test_secrets_are_not_in_pages_or_logs(app, live, client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)
    live.answer = http_error(401, "invalid apikey fake-key-for-tests")
    mark_ready(client, oid)
    assert "fake-key-for-tests" not in client.get(f"/orders/{oid}").data.decode()
    assert "fake-key-for-tests" not in (row_dicts(db_connection, oid)[0]["error_message"] or "")


def test_order_details_shows_an_unsent_pickup_notice_preview_and_a_profile_link(client, db_connection):
    login(client, "demo_staff")
    html = client.get("/orders/1043").data.decode()              # still In Progress, no SMS record yet
    assert "Pickup Notice Preview" in html and "Preview · not sent" in html
    assert "your order ORD 1043 is ready for pickup" in html
    assert 'href="/customers/1"' in html and "View Profile" in html
    # Looking at the preview writes nothing: no record, so nothing could be mistaken for a sent text.
    assert db_connection.execute("SELECT count(*) FROM notification_logs n JOIN order_stage_logs l ON l.log_id = n.stage_log_id WHERE l.order_id = 1043").fetchone()[0] == 0
