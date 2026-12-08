"""Customers: registration, duplicates, profile, measurement versions, permissions."""
from conftest import login, post


def register(client, name="Test Person", mobile="09171234567", ctype="Individual", **extra):
    data = {"name": name, "mobile": mobile, "customer_type": ctype}
    data.update(extra)
    return post(client, "/customers/new", data)


def test_only_owner_and_staff_open_customers(client):
    assert client.get("/customers").status_code == 302          # not signed in -> login
    login(client, "demo_tailor")
    assert client.get("/customers").status_code == 403


def test_directory_lists_newest_first(client, clean_db):
    login(client, "demo_staff")
    register(client, "Zed Newest", "09170000001")
    html = client.get("/customers").data.decode()
    assert html.index("Zed Newest") < html.index("Demo Customer A")     # newest registered first


def test_register_returns_the_profile_link(client, clean_db):
    login(client, "demo_staff")
    response = register(client, "  Maria  Clara ", "0917 123 4567")
    data = response.get_json()
    assert response.status_code == 200 and data["ok"]
    assert data["customer"]["name"] == "Maria Clara" and data["customer"]["mobile"] == "0917 123 4567"
    assert client.get(data["redirect"]).status_code == 200


def test_registration_validation(client, clean_db):
    login(client, "demo_staff")
    assert "name" in register(client, "", "09171234567").get_json()["errors"]
    assert "mobile" in register(client, "Bad Number", "12345").get_json()["errors"]
    assert "customer_type" in register(client, "Bad Type", "09171234567", "Other").get_json()["errors"]
    assert register(client, "A" * 81, "09171234567").status_code == 422


def test_registration_needs_a_csrf_token(client, clean_db):
    login(client, "demo_staff")
    response = client.post("/customers/new", data={"name": "No Token", "mobile": "09171234567", "customer_type": "Individual"})
    assert response.status_code == 400


def test_duplicate_detection(client, clean_db):
    login(client, "demo_staff")
    assert register(client, "Dup Person", "09175550001").status_code == 200
    exact = register(client, "dup person", "0917 555 0001")           # same name and number
    assert exact.status_code == 409 and exact.get_json()["duplicates"][0]["exact"]
    same_name = register(client, "Dup Person", "09175550002")           # same name only: needs confirmation
    assert same_name.status_code == 409 and not same_name.get_json()["duplicates"][0]["exact"]
    assert register(client, "Dup Person", "09175550002", confirm_duplicate="yes").status_code == 200


def test_edit_details_and_type_lock(client, clean_db, db_connection):
    login(client, "demo_staff")
    cid = register(client, "Edit Me", "09175550010").get_json()["customer"]["id"]
    assert post(client, f"/customers/{cid}/edit", {"name": "Edited Name", "mobile": "09175550010", "customer_type": "Bulk"}).status_code == 200
    # Demo Customer D (id 4) already has an order, so the type cannot change.
    response = post(client, "/customers/4/edit", {"name": "Demo Customer D", "mobile": "09000000004", "customer_type": "Bulk"})
    assert response.status_code == 422 and "customer_type" in response.get_json()["errors"]


def test_measurements_become_a_new_version_and_old_orders_keep_theirs(client, clean_db, db_connection):
    login(client, "demo_staff")
    cid = register(client, "Measure Me", "09175550020").get_json()["customer"]["id"]
    numbers = {"garment_type": "Polo", "m_shoulder": "16", "m_chest": "36", "m_length": "27", "m_sleeve": "8"}
    assert post(client, f"/customers/{cid}/measurements", numbers).status_code == 200
    first = db_connection.execute("SELECT measurement_id FROM measurement_records WHERE customer_id = %s", (cid,)).fetchone()[0]
    # An order made with that record
    order = post(client, "/orders/new", dict(numbers, customer_id=cid, quantity="1", total_price="500", due_date="2026-11-30", payment_method="Cash")).get_json()
    assert order["ok"]
    # The customer is re-measured: a NEW current version is saved
    numbers["m_chest"] = "38"
    assert post(client, f"/customers/{cid}/measurements", numbers).status_code == 200
    rows = db_connection.execute("SELECT measurement_id, chest, is_current FROM measurement_records WHERE customer_id = %s ORDER BY 1", (cid,)).fetchall()
    assert [(float(r[1]), r[2]) for r in rows] == [(36.0, False), (38.0, True)]
    used = db_connection.execute("SELECT measurement_id FROM orders WHERE customer_id = %s", (cid,)).fetchone()[0]
    assert used == first                                              # the old order still points at the old numbers


def test_measurement_validation(client, clean_db):
    login(client, "demo_staff")
    cid = register(client, "Bad Numbers", "09175550030").get_json()["customer"]["id"]
    response = post(client, f"/customers/{cid}/measurements", {"garment_type": "Polo", "m_shoulder": "abc", "m_chest": "-3", "m_length": "", "m_sleeve": "101"})
    errors = response.get_json()["errors"]
    assert response.status_code == 422 and set(errors) == {"m_shoulder", "m_chest", "m_length", "m_sleeve"}


def test_custom_garment_needs_a_name_and_template(client, clean_db):
    login(client, "demo_staff")
    cid = register(client, "Custom Gal", "09175550040").get_json()["customer"]["id"]
    bad = post(client, f"/customers/{cid}/measurements", {"garment_type": "Other / Custom", "m_waist": "30"})
    assert {"custom_garment", "custom_category"} <= set(bad.get_json()["errors"])
    good = post(client, f"/customers/{cid}/measurements", {"garment_type": "Other / Custom", "custom_garment": "Choir Robe", "custom_category": "lower",
                                                           "m_waist": "30", "m_hips": "38", "m_pants_length": "40", "m_inseam": "30"})
    assert good.status_code == 200


def test_profile_shows_history_and_orders(client):
    login(client, "demo_owner")
    html = client.get("/customers/1").data.decode()          # Demo Customer A has two Polo versions
    assert "Measurement History" in html and "Latest" in html and "ORD 1043" in html
    assert client.get("/customers/99999").status_code == 404


def test_customer_search_endpoint(client):
    login(client, "demo_staff")
    names = [c["name"] for c in client.get("/customers/search.json?q=school").get_json()]
    assert names == ["Demo School Group"]
    assert client.get("/customers/search.json?q=09000000004").get_json()[0]["code"] == "C-0004"
    assert client.get("/customers?q=%25").status_code == 200       # a literal % is not a wildcard


def test_customer_rows_are_clickable_and_profile_has_back_link(client):
    login(client, "demo_staff")
    html = client.get("/customers").data.decode()
    assert 'data-href="/customers/1"' in html and "cursor-pointer" in html
    assert 'href="/customers/1"' in html                                                       # the name link stays for the keyboard
    profile = client.get("/customers/1").data.decode()
    assert "Back to Customers" in profile and 'href="/customers"' in profile


def test_profile_shows_measurements_beside_history_then_order_history(client):
    login(client, "demo_staff")
    html = client.get("/customers/4").data.decode()
    saved, history, orders = html.index("Saved Measurements"), html.index("Measurement History"), html.index("Order History")
    assert saved < history < orders and "lg:col-span-2" in html[:history]              # 2/3 + 1/3 columns, then the orders
    assert "Edit Details" in html and "New Order" in html and "C-0004" in html and "View measurements" in html
    row = html.split('data-href="/orders/1042"')[1].split("</tr>")[0]
    assert row.count(">Rush<") == 1                                                       # Rush shown once in the row
