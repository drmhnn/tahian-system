"""Inventory: permissions, validation, restock, adjust, stock logs and the stock-status rules."""
from decimal import Decimal

from conftest import login, post
from helpers import stock_status

_counter = {"n": 0}


def add_material(client, **changes):
    """Add a material with a unique name. Returns (response, name)."""
    _counter["n"] += 1
    name = f"Test Cloth {_counter['n']}"
    data = {"name": name, "category": "Fabric", "unit": "m", "quantity": "10", "minimum": "4",
            "specification": "", "location": "Rack T"}
    data.update(changes)
    if "name" in changes:
        name = changes["name"]
    return post(client, "/inventory/new", data), name


def item_of(db, name):
    return db.execute("SELECT item_id, current_qty, min_threshold, unit FROM inventory_items WHERE name = %s", (name,)).fetchone()


def logs_of(db, item_id):
    return db.execute("SELECT action_type, quantity_changed, reason, user_id FROM stock_logs WHERE item_id = %s ORDER BY log_id", (item_id,)).fetchall()


def test_status_rules():
    assert stock_status(Decimal(0), Decimal(5)) == "out"
    assert stock_status(Decimal(0), Decimal(0)) == "out"          # zero is always Out of Stock
    assert stock_status(Decimal(1), Decimal(5)) == "low"
    assert stock_status(Decimal(5), Decimal(5)) == "low"          # equal to the minimum is still Low
    assert stock_status(Decimal("5.01"), Decimal(5)) == "in"


def test_tailor_and_visitors_cannot_use_inventory(client):
    assert client.get("/inventory").status_code in (302, 401, 403)
    login(client, "demo_tailor")
    assert client.get("/inventory").status_code == 403
    assert post(client, "/inventory/new", {"name": "X"}).status_code == 403
    assert post(client, "/inventory/1/restock", {"amount": "1"}).status_code == 403
    assert post(client, "/inventory/1/adjust", {"new_quantity": "1", "reason": "Damaged"}).status_code == 403


def test_owner_and_staff_see_the_page_with_labels(client):
    for who in ("demo_owner", "demo_staff"):
        login(client, who)
        html = client.get("/inventory").data.decode()
        assert "Starting quantity" in html and "Available stock right now." in html
        assert "Minimum stock" in html and "Warn at this quantity or below." in html
        assert "Low Stock Only" in html and "Stock history" in html
        post(client, "/logout")


def test_add_material_writes_item_and_opening_log(client, db_connection, clean_db):
    login(client, "demo_staff")
    response, name = add_material(client, quantity="12.5", minimum="3")
    assert response.get_json()["ok"] is True
    item = item_of(db_connection, name)
    assert item[1] == Decimal("12.50") and item[2] == Decimal("3.00")
    logs = logs_of(db_connection, item[0])
    assert len(logs) == 1 and logs[0][0] == "initial" and logs[0][1] == Decimal("12.50") and logs[0][3] is not None


def test_add_material_validation(client, db_connection, clean_db):
    login(client, "demo_owner")
    cases = [
        ({"name": ""}, "name"), ({"category": "Shoes"}, "category"), ({"unit": "kg"}, "unit"),
        ({"quantity": ""}, "quantity"), ({"quantity": "-1"}, "quantity"), ({"quantity": "abc"}, "quantity"),
        ({"minimum": ""}, "minimum"), ({"quantity": "100001"}, "quantity"),
        ({"unit": "pcs", "quantity": "2.5"}, "quantity"),            # pieces must be whole
        ({"unit": "spools", "minimum": "1.5"}, "minimum"),
    ]
    for changes, field in cases:
        response, name = add_material(client, **changes)
        assert response.status_code == 422, changes
        assert field in response.get_json()["errors"], changes
    assert db_connection.execute("SELECT count(*) FROM inventory_items WHERE name LIKE 'Test Cloth%%'").fetchone()[0] == 0


def test_duplicate_material_is_refused(client, clean_db):
    login(client, "demo_staff")
    response, name = add_material(client, specification="Blue")
    assert response.status_code == 200
    again, _ = add_material(client, name=name.upper(), specification="blue")
    assert again.status_code == 422 and "already" in again.get_json()["errors"]["name"]
    other, _ = add_material(client, name=name, specification="Red")        # a different description is a different material
    assert other.status_code == 200


def test_quantity_in_meters_allows_decimals_but_not_pieces(client, db_connection, clean_db):
    login(client, "demo_staff")
    _, name = add_material(client, unit="pcs", quantity="5", minimum="1")
    iid = item_of(db_connection, name)[0]
    bad = post(client, f"/inventory/{iid}/restock", {"amount": "1.5"})
    assert bad.status_code == 422
    good = post(client, f"/inventory/{iid}/restock", {"amount": "3"})
    assert good.get_json()["ok"] is True
    assert item_of(db_connection, name)[1] == Decimal("8")


def test_restock_adds_and_logs(client, db_connection, clean_db):
    login(client, "demo_staff")
    _, name = add_material(client, quantity="10")
    iid = item_of(db_connection, name)[0]
    assert post(client, f"/inventory/{iid}/restock", {"amount": "2.25", "note": "Supplier delivery"}).get_json()["ok"] is True
    assert item_of(db_connection, name)[1] == Decimal("12.25")
    log = logs_of(db_connection, iid)[-1]
    assert log[0] == "restock" and log[1] == Decimal("2.25") and "Supplier delivery" in log[2]
    for amount in ("0", "-3", "", "abc", "100000"):
        assert post(client, f"/inventory/{iid}/restock", {"amount": amount}).status_code == 422, amount
    assert item_of(db_connection, name)[1] == Decimal("12.25")
    assert len(logs_of(db_connection, iid)) == 2


def test_adjust_sets_actual_quantity_with_reason_and_user(client, db_connection, clean_db):
    login(client, "demo_owner")
    _, name = add_material(client, quantity="10", minimum="2")
    iid = item_of(db_connection, name)[0]
    ok = post(client, f"/inventory/{iid}/adjust", {"new_quantity": "7.5", "reason": "Damaged", "note": "Water stain"})
    assert ok.get_json()["ok"] is True
    assert item_of(db_connection, name)[1] == Decimal("7.50")
    log = logs_of(db_connection, iid)[-1]
    assert log[0] == "adjust" and log[1] == Decimal("-2.50") and log[2].startswith("Damaged") and "Water stain" in log[2]
    owner_id = db_connection.execute("SELECT user_id FROM users WHERE username = 'demo_owner'").fetchone()[0]
    assert log[3] == owner_id


def test_adjust_validation_and_no_negative_stock(client, db_connection, clean_db):
    login(client, "demo_staff")
    _, name = add_material(client, quantity="5")
    iid = item_of(db_connection, name)[0]
    bad_cases = [
        {"new_quantity": "-1", "reason": "Damaged"},                 # no negative stock
        {"new_quantity": "abc", "reason": "Damaged"},
        {"new_quantity": "", "reason": "Damaged"},
        {"new_quantity": "3", "reason": ""},                         # reason required
        {"new_quantity": "3", "reason": "Because"},                  # not in the list
        {"new_quantity": "3", "reason": "Other"},                    # Other needs a note
        {"new_quantity": "5", "reason": "Damaged"},                  # same as the current stock
    ]
    for data in bad_cases:
        assert post(client, f"/inventory/{iid}/adjust", data).status_code == 422, data
    assert item_of(db_connection, name)[1] == Decimal("5")
    assert len(logs_of(db_connection, iid)) == 1
    assert post(client, f"/inventory/{iid}/adjust", {"new_quantity": "0", "reason": "Stock Count Correction"}).get_json()["ok"] is True
    assert item_of(db_connection, name)[1] == Decimal("0")
    assert post(client, f"/inventory/{iid}/adjust", {"new_quantity": "2", "reason": "Other", "note": "Found in the back room"}).get_json()["ok"] is True


def test_unknown_item_gives_404(client):
    login(client, "demo_staff")
    assert post(client, "/inventory/99999999/restock", {"amount": "1"}).status_code == 404
    assert post(client, "/inventory/99999999/adjust", {"new_quantity": "1", "reason": "Damaged"}).status_code == 404


def test_page_shows_status_filter_and_history(client, db_connection, clean_db):
    login(client, "demo_staff")
    _, ok_name = add_material(client, quantity="50", minimum="5")
    _, low_name = add_material(client, quantity="3", minimum="5")
    _, out_name = add_material(client, quantity="0", minimum="5")
    html = client.get("/inventory").data.decode()
    for name, status in ((ok_name, "in"), (low_name, "low"), (out_name, "out")):
        row = html[html.index(name) - 400:html.index(name)]
        assert f'data-stock-status="{status}"' in row, name
    low = client.get("/inventory?low=1").data.decode().split('id="history"')[0]       # the materials table only (history lists every change)
    assert low_name in low and out_name in low and ok_name not in low
    found = client.get("/inventory?q=" + low_name.split()[-1].lower() + "&category=Fabric").data.decode()
    assert low_name in found
    iid = item_of(db_connection, low_name)[0]
    history = client.get(f"/inventory?item={iid}").data.decode()
    assert "Opening stock" in history
    assert client.get("/inventory?item=abc&category=Bogus").status_code == 200       # junk in the URL is ignored
