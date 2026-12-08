"""Three-stage production: Kanban, the central stage endpoint, tailor limits, Manage Tailors."""
from decimal import Decimal

from conftest import login, post
from test_orders import make_customer, make_order, order_id_of


def new_order(client, **changes):
    return order_id_of(make_order(client, make_customer(client), **changes))


def stage_of(db, oid):
    return db.execute("SELECT stage, claimed_date FROM orders WHERE order_id = %s", (oid,)).fetchone()


def move(client, oid, new_stage, expected, **extra):
    data = {"new_stage": new_stage, "expected_stage": expected}
    data.update(extra)
    return post(client, f"/orders/{oid}/stage", data)


def test_no_obsolete_stage_anywhere(client, db_connection):
    from helpers import STAGE_LABELS
    from production import STAGES
    assert STAGES == ["in_progress", "ready", "claimed"] and list(STAGE_LABELS) == STAGES
    login(client, "demo_owner")
    for url in ("/", "/production", "/orders", "/orders/1042", "/orders/new"):
        text = client.get(url).data.decode().lower()
        assert "cutting" not in text and "sewing" not in text, url
    post(client, "/logout")
    assert db_connection.execute("SELECT count(*) FROM orders WHERE stage NOT IN ('in_progress', 'ready', 'claimed')").fetchone()[0] == 0


def test_kanban_shows_three_columns_in_order(client):
    login(client, "demo_staff")
    html = client.get("/production").data.decode()
    assert html.index("In Progress") < html.index("Ready for Pickup") < html.index("Claimed")
    assert "ORD 1042" in html and "ORD 1041" in html and "ORD 1039" in html
    post(client, "/logout")
    login(client, "demo_tailor")
    assert client.get("/production").status_code == 403


def positions(html, *ids):
    """Where each card is in the page (cards of an earlier column come first, then the next column)."""
    return [html.index(f"ORD {oid}</span>") for oid in ids]


def test_kanban_sorts_by_deadline_in_both_active_columns(client, clean_db, db_connection):
    login(client, "demo_owner")
    plain_late = new_order(client, due_date="2026-12-20")
    plain_early = new_order(client, due_date="2026-12-01")
    rush_late = new_order(client, due_date="2026-12-25", is_rush="on")
    rush_early = new_order(client, due_date="2026-12-05", is_rush="on")
    overdue = new_order(client, due_date="2026-11-30")           # overdue and not Rush: simply the earliest date
    db_connection.execute("UPDATE orders SET order_date = '2026-10-01', due_date = '2026-10-05' WHERE order_id = %s", (overdue,))
    db_connection.commit()
    expected = [overdue, plain_early, rush_early, plain_late, rush_late]       # by date only; Rush does not jump ahead
    for column in ("in_progress", "ready"):
        if column == "ready":
            for oid in expected:
                move(client, oid, "ready", "in_progress")
        html = client.get("/production").data.decode()
        assert sorted(expected, key=lambda oid: positions(html, oid)[0]) == expected, column
    # An order with no promised date goes last.
    db_connection.execute("UPDATE orders SET due_date = NULL WHERE order_id = %s", (plain_early,))
    db_connection.commit()
    html = client.get("/production").data.decode()
    assert positions(html, rush_late)[0] < positions(html, plain_early)[0]


def test_earlier_ordinary_order_beats_later_rush_everywhere(client, clean_db):
    login(client, "demo_owner")
    ordinary = new_order(client, due_date="2026-12-08", tailor_id="1")
    rush = new_order(client, due_date="2026-12-15", is_rush="on", tailor_id="1")
    assert positions(client.get("/production").data.decode(), ordinary)[0] < positions(client.get("/production").data.decode(), rush)[0]
    from test_orders import listed_ids
    urgent = listed_ids(client, "/orders?sort=urgent")
    assert urgent.index(ordinary) < urgent.index(rush)
    post(client, "/logout")
    login(client, "demo_tailor")                                                # My Work belongs to Demo Tailor A (tailor 1)
    html = client.get("/my-work").data.decode()
    assert html.index(f"ORD {ordinary}") < html.index(f"ORD {rush}")


def test_same_deadline_rush_first_then_older_then_lower_number(client, clean_db, db_connection):
    login(client, "demo_owner")
    first, second, rush = (new_order(client, due_date="2026-12-10") for _ in range(3))
    older = new_order(client, due_date="2026-12-10")
    db_connection.execute("UPDATE orders SET is_rush = true WHERE order_id = %s", (rush,))
    db_connection.execute("UPDATE orders SET order_date = '2026-10-01' WHERE order_id = %s", (older,))
    db_connection.commit()
    html = client.get("/production").data.decode()
    assert sorted([first, second, rush, older], key=lambda oid: positions(html, oid)[0]) == [rush, older, first, second]


def test_sorting_stays_correct_after_a_stage_change(client, clean_db):
    login(client, "demo_owner")
    rush = new_order(client, due_date="2026-12-25", is_rush="on")
    plain = new_order(client, due_date="2026-12-01")
    move(client, plain, "ready", "in_progress")
    move(client, rush, "ready", "in_progress")
    html = client.get("/production").data.decode()
    assert positions(html, plain)[0] < positions(html, rush)[0]                 # the earlier date leads the Ready column too
    move(client, plain, "in_progress", "ready")                                  # back to In Progress
    html = client.get("/production").data.decode()
    assert positions(html, plain)[0] < positions(html, rush)[0]                 # In Progress column now comes before Ready


def test_claimed_column_newest_claim_first(client, clean_db, db_connection):
    login(client, "demo_owner")
    a, b, c = (new_order(client, down_payment="1000") for _ in range(3))
    for oid in (a, b, c):
        move(client, oid, "ready", "in_progress")
    move(client, a, "claimed", "ready")
    move(client, b, "claimed", "ready")                                          # b claimed after a, on the same day
    db_connection.execute("UPDATE orders SET order_date = '2026-10-10' WHERE order_id = %s", (c,))
    db_connection.commit()                                       # (an open change would lock the row for the app)
    move(client, c, "claimed", "ready")
    db_connection.execute("UPDATE orders SET claimed_date = '2026-10-20' WHERE order_id = %s", (c,))     # c claimed on an earlier day
    db_connection.commit()
    html = client.get("/production").data.decode()
    pa, pb, pc = positions(html, a, b, c)
    assert pb < pa < pc            # newest day first; on the same day the later claim first


def test_stage_flow_history_and_claim_date(client, clean_db, db_connection):
    login(client, "demo_staff")
    oid = new_order(client, down_payment="1000")
    assert stage_of(db_connection, oid) == ("in_progress", None)
    move(client, oid, "ready", "in_progress")
    assert stage_of(db_connection, oid)[0] == "ready"
    move(client, oid, "claimed", "ready")
    stage, claimed = stage_of(db_connection, oid)
    assert stage == "claimed" and str(claimed) == "2026-10-28"
    history = db_connection.execute("SELECT previous_stage, new_stage FROM order_stage_logs WHERE order_id = %s ORDER BY log_id", (oid,)).fetchall()
    assert history == [(None, "in_progress"), ("in_progress", "ready"), ("ready", "claimed")]


def test_no_skipping_and_stale_pages_refused(client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = new_order(client)
    move(client, oid, "claimed", "in_progress")                  # skips Ready
    assert stage_of(db_connection, oid)[0] == "in_progress"
    move(client, oid, "ready", "ready")                          # page was out of date
    assert stage_of(db_connection, oid)[0] == "in_progress"
    move(client, oid, "sewing", "in_progress")                   # obsolete stage name
    move(client, oid, "bogus", "in_progress")
    assert stage_of(db_connection, oid)[0] == "in_progress"


def test_duplicate_request_is_applied_once(client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = new_order(client)
    token = "6f1d3a52-8c1b-4a52-9d1e-0b6d3b9b7c11"
    move(client, oid, "ready", "in_progress", request_id=token)
    response = move(client, oid, "ready", "in_progress", request_id=token, follow_redirects=True)
    assert stage_of(db_connection, oid)[0] == "ready"
    assert db_connection.execute("SELECT count(*) FROM order_stage_logs WHERE order_id = %s", (oid,)).fetchone()[0] == 2


def test_unpaid_claim_needs_confirmation_and_stays_unpaid(client, clean_db, db_connection):
    login(client, "demo_staff")
    oid = new_order(client, down_payment="400")
    move(client, oid, "ready", "in_progress")
    response = move(client, oid, "claimed", "ready")             # no confirmation
    assert response.status_code == 302 and "claim=confirm" in response.headers["Location"]
    assert stage_of(db_connection, oid)[0] == "ready"
    page = client.get(f"/orders/{oid}?claim=confirm").data.decode()
    assert "Unpaid balance" in page and "Claim anyway" in page
    move(client, oid, "claimed", "ready", confirm_unpaid="yes")
    assert stage_of(db_connection, oid)[0] == "claimed"
    paid = db_connection.execute("SELECT sum(amount) FROM payments WHERE order_id = %s", (oid,)).fetchone()[0]
    assert paid == Decimal("400")                                 # claiming never marks it paid


def test_corrections_back_and_unclaim(client, clean_db, db_connection):
    login(client, "demo_staff")
    oid = new_order(client, down_payment="1000")
    move(client, oid, "ready", "in_progress")
    move(client, oid, "in_progress", "ready")                    # staff may correct Ready -> In Progress
    assert stage_of(db_connection, oid)[0] == "in_progress"
    move(client, oid, "ready", "in_progress")
    move(client, oid, "claimed", "ready")
    move(client, oid, "ready", "claimed")                        # staff may NOT take a claimed order back
    assert stage_of(db_connection, oid)[0] == "claimed"
    post(client, "/logout")
    login(client, "demo_owner")
    move(client, oid, "ready", "claimed")                        # the owner may; the claim date is cleared
    assert stage_of(db_connection, oid) == ("ready", None)


def test_tailor_can_only_mark_own_orders_ready(client, clean_db, db_connection):
    login(client, "demo_staff")
    mine = new_order(client, tailor_id="1", down_payment="1000")            # Demo Tailor A (demo_tailor)
    theirs = new_order(client, tailor_id="2", down_payment="1000")          # Demo Tailor B
    nobody = new_order(client, tailor_id="")
    post(client, "/logout")
    login(client, "demo_tailor")
    html = client.get("/my-work").data.decode()
    assert f"ORD {mine}" in html and f"ORD {theirs}" not in html and f"ORD {nobody}" not in html
    assert "Mark Ready for Pickup" in html and "Cutting" not in html and "Sewing" not in html and "Fitting" not in html
    move(client, theirs, "ready", "in_progress")                 # someone else's order
    move(client, nobody, "ready", "in_progress")
    assert stage_of(db_connection, theirs)[0] == "in_progress" and stage_of(db_connection, nobody)[0] == "in_progress"
    move(client, mine, "ready", "in_progress")
    assert stage_of(db_connection, mine)[0] == "ready"
    move(client, mine, "claimed", "ready", confirm_unpaid="yes")           # tailors cannot claim
    move(client, mine, "in_progress", "ready")                              # or move backwards
    assert stage_of(db_connection, mine)[0] == "ready"
    assert f"/orders/{mine}/stage" not in client.get("/my-work").data.decode()       # no button any more


def test_tailor_cannot_reach_management_pages(client):
    login(client, "demo_tailor")
    for url in ("/orders/1043", "/orders/1043/slip", "/production", "/tailors", "/customers"):
        assert client.get(url).status_code == 403, url
    assert post(client, "/orders/1043/assign", {"tailor_id": "1"}).status_code == 403


def test_kanban_assign_controls_for_owner_and_staff(client):
    for who in ("demo_owner", "demo_staff"):
        login(client, who)
        assert "Change tailor" in client.get("/production").data.decode()
        post(client, "/logout")


def test_kanban_filters_and_search(client):
    login(client, "demo_owner")
    html = client.get("/production?tailor=2").data.decode()
    assert "ORD 1041" in html and "ORD 1042" not in html
    html = client.get("/production?tailor=unassigned").data.decode()
    assert "ORD 1039" in html and "ORD 1043" not in html
    # Search is done in the browser: every card is on the page and carries its search text.
    html = client.get("/production?q=ORD+1043").data.decode()
    assert 'data-text="ord 1043 ' in html and 'data-text="ord 1042 ' in html
    assert 'search: "ORD 1043"' in html                      # ?q= only pre-fills the search box
    assert client.get("/production?q=%25&tailor=zzz").status_code == 200


def test_manage_tailors_is_owner_only(client):
    login(client, "demo_staff")
    assert client.get("/tailors").status_code == 403
    assert post(client, "/tailors/new", {"name": "Hacker"}).status_code == 403


def test_add_edit_deactivate_tailor(client, clean_db, db_connection):
    login(client, "demo_owner")
    assert "Demo Tailor A" in client.get("/tailors").data.decode()
    assert post(client, "/tailors/new", {"name": "A"}).status_code == 422
    assert post(client, "/tailors/new", {"name": "Demo Tailor A"}).status_code == 422          # duplicate name
    assert post(client, "/tailors/new", {"name": "Bad Phone", "contact": "123"}).status_code == 422
    assert post(client, "/tailors/new", {"name": "Linked Wrongly", "user_id": "3"}).status_code == 422   # account already linked
    ok = post(client, "/tailors/new", {"name": "Ana Cruz", "contact": "0917 000 1111"})
    assert ok.status_code == 200
    tid = db_connection.execute("SELECT tailor_id FROM tailors WHERE full_name = 'Ana Cruz'").fetchone()[0]
    assert post(client, f"/tailors/{tid}/edit", {"name": "Ana M. Cruz", "contact": "09170001111"}).status_code == 200
    assert post(client, "/tailors/new", {"name": "Other", "contact": "09170001111"}).status_code == 422   # contact used
    assert "Ana M. Cruz" in client.get("/tailors").data.decode()
    post(client, f"/tailors/{tid}/status", {"active": "no"})
    assert db_connection.execute("SELECT is_active FROM tailors WHERE tailor_id = %s", (tid,)).fetchone()[0] is False
    assert f'<option value="{tid}">' not in client.get("/orders/new").data.decode()          # not offered for new orders
    post(client, f"/tailors/{tid}/status", {"active": "yes"})
    assert db_connection.execute("SELECT is_active FROM tailors WHERE tailor_id = %s", (tid,)).fetchone()[0] is True


def test_deactivated_tailor_keeps_their_orders(client, clean_db, db_connection):
    login(client, "demo_owner")
    post(client, "/tailors/new", {"name": "Short Stay"})
    tid = db_connection.execute("SELECT tailor_id FROM tailors WHERE full_name = 'Short Stay'").fetchone()[0]
    oid = new_order(client, tailor_id=str(tid))
    post(client, f"/tailors/{tid}/status", {"active": "no"})
    assert db_connection.execute("SELECT tailor_id FROM orders WHERE order_id = %s", (oid,)).fetchone()[0] == tid
    assert "Short Stay" in client.get(f"/orders/{oid}").data.decode()
