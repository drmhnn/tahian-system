"""Orders: creating, validation, payments, details, assignment, Rush and the job slip."""
import itertools
from decimal import Decimal

from conftest import login, post

POLO = {"garment_type": "Polo", "m_shoulder": "16", "m_chest": "36", "m_length": "27", "m_sleeve": "8"}


_numbers = itertools.count(1)


def make_customer(client, name=None, mobile=None, ctype="Individual"):
    """Every call registers a different customer (new name and number), so duplicate detection never interferes."""
    number = next(_numbers)
    name = name or "Order Customer %d" % number
    mobile = mobile or "0917666%04d" % number
    return post(client, "/customers/new", {"name": name, "mobile": mobile, "customer_type": ctype}).get_json()["customer"]["id"]


def make_order(client, customer_id, **changes):
    data = dict(POLO, customer_id=customer_id, quantity="2", total_price="1000", due_date="2026-11-15", payment_method="Cash",
                design_notes="Slim fit please")
    data.update(changes)
    return post(client, "/orders/new", data)


def order_id_of(response):
    return int(response.get_json()["redirect"].rsplit("/", 1)[1])


def test_create_order_page_and_permissions(client):
    assert client.get("/orders/new").status_code == 302
    login(client, "demo_tailor")
    assert client.get("/orders/new").status_code == 403
    assert client.get("/orders").status_code == 403
    post(client, "/logout")
    login(client, "demo_staff")
    html = client.get("/orders/new").data.decode()
    assert "Leave unassigned" in html and "Demo Tailor A" in html and "Demo Inactive Tailor" not in html
    assert "Other / Custom" in html and "Rush order" in html and "Quantity" in html


def test_create_order_saves_everything_in_one_go(client, clean_db, db_connection):
    login(client, "demo_staff")
    cid = make_customer(client)
    response = make_order(client, cid, down_payment="400", is_rush="on", tailor_id="1")
    assert response.status_code == 200
    oid = order_id_of(response)
    row = db_connection.execute("SELECT stage, quantity, is_rush, tailor_id, total_price, order_date, due_date, design_notes, measurement_id FROM orders WHERE order_id = %s", (oid,)).fetchone()
    assert row[0] == "in_progress" and row[1] == 2 and row[2] is True and row[3] == 1
    assert row[4] == Decimal("1000") and str(row[5]) == "2026-10-28" and row[7] == "Slim fit please" and row[8] is not None
    pay = db_connection.execute("SELECT amount, payment_kind, payment_method, payment_date FROM payments WHERE order_id = %s", (oid,)).fetchall()
    assert [(p[0], p[1], p[2]) for p in pay] == [(Decimal("400"), "down_payment", "Cash")] and str(pay[0][3]) == "2026-10-28"
    log = db_connection.execute("SELECT previous_stage, new_stage FROM order_stage_logs WHERE order_id = %s", (oid,)).fetchall()
    assert log == [(None, "in_progress")]


def test_unassigned_and_no_down_payment(client, clean_db, db_connection):
    login(client, "demo_staff")
    oid = order_id_of(make_order(client, make_customer(client), tailor_id=""))
    assert db_connection.execute("SELECT tailor_id FROM orders WHERE order_id = %s", (oid,)).fetchone()[0] is None
    assert db_connection.execute("SELECT count(*) FROM payments WHERE order_id = %s", (oid,)).fetchone()[0] == 0


def test_full_down_payment_is_a_full_payment(client, clean_db, db_connection):
    login(client, "demo_staff")
    oid = order_id_of(make_order(client, make_customer(client), down_payment="1000"))
    assert db_connection.execute("SELECT payment_kind FROM payments WHERE order_id = %s", (oid,)).fetchone()[0] == "full"


def test_order_validation(client, clean_db, db_connection):
    login(client, "demo_staff")
    cid = make_customer(client)
    before = db_connection.execute("SELECT count(*) FROM orders").fetchone()[0]

    def errors(**changes):
        response = make_order(client, cid, **changes)
        assert response.status_code == 422, changes
        return response.get_json()["errors"]

    assert "quantity" in errors(quantity="0")
    assert "quantity" in errors(quantity="1.5")
    assert "quantity" in errors(quantity="10001")
    assert "total_price" in errors(total_price="0")
    assert "total_price" in errors(total_price="abc")
    assert "total_price" in errors(total_price="99999999999")
    assert "due_date" in errors(due_date="2026-10-27")          # earlier than the order date (demo date 2026-10-28)
    assert "due_date" in errors(due_date="not a date")
    assert "due_date" in errors(due_date="2030-01-01")
    assert "down_payment" in errors(down_payment="1000.01")     # more than the total
    assert "down_payment" in errors(down_payment="-5")
    assert "tailor_id" in errors(tailor_id="3")                 # inactive tailor
    assert "tailor_id" in errors(tailor_id="abc")
    assert "design_notes" in errors(design_notes="x" * 501)
    assert "m_chest" in errors(m_chest="")
    assert "customer_id" in post(client, "/orders/new", dict(POLO, customer_id="99999", quantity="1", total_price="5", due_date="2026-11-30")).get_json()["errors"]
    assert db_connection.execute("SELECT count(*) FROM orders").fetchone()[0] == before    # nothing half-saved


def test_due_date_today_is_allowed(client, clean_db):
    login(client, "demo_staff")
    assert make_order(client, make_customer(client), due_date="2026-10-28").status_code == 200


def test_reusing_unchanged_measurements_does_not_add_a_version(client, clean_db, db_connection):
    login(client, "demo_staff")
    cid = make_customer(client)
    make_order(client, cid)
    make_order(client, cid)                                      # same numbers again: reuse
    count = lambda: db_connection.execute("SELECT count(*) FROM measurement_records WHERE customer_id = %s", (cid,)).fetchone()[0]
    assert count() == 1
    make_order(client, cid, m_chest="40")                        # changed numbers: a new version
    assert count() == 2


def test_bulk_customer_measurements_are_optional(client, clean_db, db_connection):
    login(client, "demo_staff")
    cid = make_customer(client, "Bulk Org", "09176660002", "Bulk")
    bare = {"garment_type": "Polo", "customer_id": cid, "quantity": "30", "total_price": "9000", "due_date": "2026-11-30"}
    response = post(client, "/orders/new", bare)
    assert response.status_code == 200
    oid = order_id_of(response)
    assert db_connection.execute("SELECT measurement_id FROM orders WHERE order_id = %s", (oid,)).fetchone()[0] is None


def test_other_custom_garment_order(client, clean_db, db_connection):
    login(client, "demo_staff")
    cid = make_customer(client)
    response = post(client, "/orders/new", {"customer_id": cid, "garment_type": "Other / Custom", "custom_garment": "Choir Robe", "custom_category": "upper",
                                            "m_shoulder": "17", "m_chest": "40", "m_length": "45", "m_sleeve": "24",
                                            "quantity": "1", "total_price": "2500", "due_date": "2026-11-20"})
    assert response.status_code == 200
    assert db_connection.execute("SELECT garment_type FROM orders WHERE order_id = %s", (order_id_of(response),)).fetchone()[0] == "Choir Robe"


def test_order_details_page(client, clean_db):
    login(client, "demo_owner")
    html = client.get("/orders/1043").data.decode()
    assert "ORD 1043" in html and "₱1,300.00" in html and "Record Payment" in html and "Change tailor" in html
    assert client.get("/orders/999999").status_code == 404


def test_payments_and_balance(client, clean_db, db_connection):
    login(client, "demo_staff")
    oid = order_id_of(make_order(client, make_customer(client), down_payment="300"))
    paid = lambda: db_connection.execute("SELECT coalesce(sum(amount), 0) FROM payments WHERE order_id = %s", (oid,)).fetchone()[0]
    post(client, f"/orders/{oid}/payments", {"amount": "200", "payment_method": "GCash"})
    assert paid() == Decimal("500")
    kinds = [r[0] for r in db_connection.execute("SELECT payment_kind FROM payments WHERE order_id = %s ORDER BY payment_id", (oid,)).fetchall()]
    assert kinds == ["down_payment", "partial"]
    post(client, f"/orders/{oid}/payments", {"amount": "500.01", "payment_method": "Cash"})     # more than the balance
    assert paid() == Decimal("500")
    post(client, f"/orders/{oid}/payments", {"amount": "-1", "payment_method": "Cash"})
    post(client, f"/orders/{oid}/payments", {"amount": "10", "payment_method": "Bitcoin"})
    assert paid() == Decimal("500")
    post(client, f"/orders/{oid}/payments", {"amount": "500", "payment_method": "Cash"})
    assert paid() == Decimal("1000")
    assert db_connection.execute("SELECT payment_kind FROM payments WHERE order_id = %s ORDER BY payment_id DESC LIMIT 1", (oid,)).fetchone()[0] == "full"
    post(client, f"/orders/{oid}/payments", {"amount": "1", "payment_method": "Cash"})          # already fully paid
    assert paid() == Decimal("1000")


def test_payments_are_staff_and_owner_only(client, clean_db):
    login(client, "demo_tailor")
    assert post(client, "/orders/1043/payments", {"amount": "10", "payment_method": "Cash"}).status_code == 403


def history_counts(db):
    """Row counts of every table that must NOT change when only the tailor changes."""
    return [db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("order_stage_logs", "payments", "stock_logs", "notification_logs")]


def test_owner_and_staff_assign_but_tailor_cannot(client, clean_db, db_connection):
    login(client, "demo_staff")
    oid = order_id_of(make_order(client, make_customer(client), tailor_id=""))
    tailor = lambda: db_connection.execute("SELECT tailor_id FROM orders WHERE order_id = %s", (oid,)).fetchone()[0]
    before = history_counts(db_connection)
    post(client, f"/orders/{oid}/assign", {"tailor_id": "1"})                     # Staff assigns
    assert tailor() == 1
    post(client, f"/orders/{oid}/assign", {"tailor_id": "2"})                     # Staff reassigns
    assert tailor() == 2
    post(client, f"/orders/{oid}/assign", {"tailor_id": "3"})                     # inactive tailor refused
    assert tailor() == 2
    post(client, f"/orders/{oid}/assign", {"tailor_id": "abc"})                   # nonsense refused
    assert tailor() == 2
    post(client, f"/orders/{oid}/assign", {"tailor_id": ""})                      # Leave unassigned
    assert tailor() is None
    assert history_counts(db_connection) == before                                # no payments, stock, notification or stage rows
    post(client, "/logout")
    login(client, "demo_owner")
    post(client, f"/orders/{oid}/assign", {"tailor_id": "1"})                     # Owner still can
    assert tailor() == 1
    post(client, "/logout")
    login(client, "demo_tailor")
    assert post(client, f"/orders/{oid}/assign", {"tailor_id": "2"}).status_code == 403
    assert tailor() == 1


def test_staff_sees_assign_controls_and_rush_stays_owner_only(client, clean_db, db_connection):
    login(client, "demo_staff")
    oid = order_id_of(make_order(client, make_customer(client), tailor_id=""))
    assert "Change tailor" in client.get(f"/orders/{oid}").data.decode()
    assert "Assign tailor" in client.get("/production").data.decode()
    assert post(client, f"/orders/{oid}/rush", {"is_rush": "yes"}).status_code == 403          # unrelated permission not widened
    assert "Mark as Rush" not in client.get(f"/orders/{oid}").data.decode()
    post(client, "/logout")
    login(client, "demo_owner")
    post(client, f"/orders/{oid}/rush", {"is_rush": "yes"})
    assert db_connection.execute("SELECT is_rush FROM orders WHERE order_id = %s", (oid,)).fetchone()[0] is True


def test_staff_can_choose_a_tailor_when_creating_an_order(client, clean_db, db_connection):
    login(client, "demo_staff")
    oid = order_id_of(make_order(client, make_customer(client), tailor_id="2"))
    assert db_connection.execute("SELECT tailor_id FROM orders WHERE order_id = %s", (oid,)).fetchone()[0] == 2


def test_claimed_orders_cannot_be_reassigned(client, db_connection):
    before = db_connection.execute("SELECT tailor_id FROM orders WHERE order_id = 1039").fetchone()[0]
    for who in ("demo_owner", "demo_staff"):
        login(client, who)
        response = post(client, "/orders/1039/assign", {"tailor_id": "1"}, follow_redirects=True)
        assert b"can no longer be reassigned" in response.data
        assert "Change tailor" not in client.get("/orders/1039").data.decode()
        post(client, "/logout")
    assert db_connection.execute("SELECT tailor_id FROM orders WHERE order_id = 1039").fetchone()[0] == before


def test_orders_list_filters(client):
    login(client, "demo_staff")
    html = lambda url: client.get(url).data.decode()
    assert "ORD 1042" in html("/orders?stage=in_progress") and "ORD 1041" not in html("/orders?stage=in_progress")
    assert "ORD 1041" in html("/orders?stage=ready") and "ORD 1039" not in html("/orders?stage=ready")
    assert "ORD 1039" in html("/orders?stage=claimed")
    assert "ORD 1043" in html("/orders?pay=unpaid") and "ORD 1041" not in html("/orders?pay=unpaid")
    assert "ORD 1041" in html("/orders?tailor=2") and "ORD 1042" not in html("/orders?tailor=2")
    assert "ORD 1041" in html("/orders?q=1041") and "ORD 1042" not in html("/orders?q=ORD+1041")
    assert "ORD 1043" in html("/orders?q=customer+a")
    assert "ORD 1042" in html("/orders?stage=active&due=today")
    assert client.get("/orders?stage=bad&page=-3&tailor=x'%20OR%201=1").status_code == 200


def test_job_slip_has_real_data(client):
    login(client, "demo_staff")
    html = client.get("/orders/1043/slip").data.decode()
    assert "Morsons HOME Industries" in html and "Demo tailoring instructions" in html and "₱1,300.00" in html
    assert "Quantity" in html and "morsons-logo.png" in html and "not available yet" in html


def test_payment_modal_opens_from_the_unpaid_warning_link(client):
    login(client, "demo_staff")
    unpaid = client.get("/orders/1043?pay=1").data.decode()                         # balance 1300
    assert "payOpen: true" in unpaid and 'value="1300.00"' in unpaid                  # modal opens with the real balance
    assert "payOpen: false" in client.get("/orders/1043").data.decode()               # normal visit: closed
    assert "payOpen: false" in client.get("/orders/1040?pay=1").data.decode()         # fully paid: nothing to pay, stays closed
    assert "claim.pay" in client.get("/production").data.decode()                     # the Kanban warning links to ?pay=1


def test_whole_order_row_is_clickable_but_the_id_link_remains(client):
    login(client, "demo_staff")
    html = client.get("/orders").data.decode()
    assert "window.location.href = '/orders/1043'" in html and "cursor-pointer" in html
    assert 'aria-label="Open order 1043 for' in html and "closest('a, button, input, select, label')" in html
