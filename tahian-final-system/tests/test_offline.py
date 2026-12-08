"""Offline help for the Tailor's "Mark Ready for Pickup" (server side).
The browser half (storing the tap and sending it again) is JavaScript and is checked in a real browser, see docs/USER-GUIDE.md, "Offline behaviour".
Here we check the part that must be safe: a repeated or late request is never counted twice and never allowed when it should not be."""
from conftest import login, post
from test_sms import ready_order, row_dicts, stage


def ask_json(client, oid, expected="in_progress", request_id="", **extra):
    from conftest import csrf
    data = {"new_stage": "ready", "expected_stage": expected, "request_id": request_id, "csrf_token": csrf(client)}
    data.update(extra)
    return client.post(f"/orders/{oid}/stage", data=data, headers={"Accept": "application/json"})


def test_json_answer_for_saved_repeated_and_late_updates(client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)
    post(client, "/logout")
    login(client, "demo_tailor")
    same = "0a0b0c0d-1111-4222-8333-aaaabbbbcccc"
    first = ask_json(client, oid, request_id=same)
    assert first.get_json()["result"] == "ok" and stage(db_connection, oid) == "ready"
    again = ask_json(client, oid, request_id=same)                         # the phone sent it again after the connection returned
    assert again.get_json()["result"] == "duplicate"
    late = ask_json(client, oid, request_id="0a0b0c0d-1111-4222-8333-ddddeeeeffff")   # a different tap on an order that is already Ready
    assert late.get_json()["result"] == "stale"
    assert db_connection.execute("SELECT count(*) FROM order_stage_logs WHERE order_id = %s AND new_stage = 'ready'", (oid,)).fetchone()[0] == 1
    assert len(row_dicts(db_connection, oid)) == 1                          # one SMS record in total


def test_a_queued_update_is_refused_if_someone_else_changed_the_order_or_it_is_not_theirs(client, clean_db, db_connection):
    login(client, "demo_owner")
    changed, not_mine = ready_order(client), ready_order(client, tailor_id="2")
    post(client, f"/orders/{changed}/stage", {"new_stage": "ready", "expected_stage": "in_progress"})
    post(client, f"/orders/{changed}/stage", {"new_stage": "in_progress", "expected_stage": "ready"})   # Staff corrected it meanwhile (stage is In Progress again)
    post(client, f"/orders/{changed}/stage", {"new_stage": "ready", "expected_stage": "in_progress"})   # and finished it
    post(client, "/logout")
    login(client, "demo_tailor")
    assert ask_json(client, changed, request_id="0a0b0c0d-1111-4222-8333-000000000001").get_json()["result"] == "stale"
    assert ask_json(client, not_mine, request_id="0a0b0c0d-1111-4222-8333-000000000002").get_json()["result"] == "denied"
    assert stage(db_connection, not_mine) == "in_progress"
    assert ask_json(client, 999999, request_id="0a0b0c0d-1111-4222-8333-000000000003").get_json()["result"] == "missing"


def test_signed_out_phone_gets_no_json_and_changes_nothing(client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = ready_order(client)
    post(client, "/logout")
    response = client.post(f"/orders/{oid}/stage", data={"new_stage": "ready", "expected_stage": "in_progress"}, headers={"Accept": "application/json"})
    assert response.status_code in (302, 400, 401, 403) and not (response.is_json and response.get_json().get("result") == "ok")
    assert stage(db_connection, oid) == "in_progress"


def test_the_workspace_stores_only_three_fields_and_keeps_the_normal_form(client, clean_db):
    login(client, "demo_owner")
    oid = ready_order(client)
    post(client, "/logout")
    login(client, "demo_tailor")
    html = client.get("/my-work").data.decode()
    assert 'x-data="tailorQueue(' in html and "Waiting to sync. Not saved yet." in html
    assert f'action="/orders/{oid}/stage"' in html and 'name="csrf_token"' in html          # still a normal form without JavaScript
    store = html.split("function tailorQueue")[1]
    assert "{ order_id: orderId, request_id: requestId, expected_stage: stage }" in store
    assert "customer" not in store.lower() and "mobile" not in store.lower() and "measure" not in store.split("localStorage")[0][-200:].lower()


def test_a_tap_made_while_signed_out_is_kept_not_dropped(client, clean_db):
    """Found in the browser: an online but signed-out phone said "still waiting" while nothing was queued. The script must queue it."""
    login(client, "demo_owner")
    ready_order(client)
    post(client, "/logout")
    login(client, "demo_tailor")
    script = client.get("/my-work").data.decode().split("async finish(")[1].split("async sync(")[0]
    assert "answer.result === 'login'" in script and "this.add(" in script.split("answer.result === 'login'")[1].split("return;")[0]
