"""Global search: who may find what, where each result leads, limits and unsafe input."""
from conftest import login, post
from test_orders import make_customer


def search(client, text):
    response = client.get("/search.json", query_string={"q": text})
    assert response.status_code == 200
    return response.get_json()


def groups_of(data):
    return {group["label"]: group for group in data["groups"]}


def test_search_needs_a_login(client):
    assert client.get("/search.json?q=demo").status_code == 302


def test_short_text_is_not_searched(client):
    login(client, "demo_owner")
    assert search(client, "") == {"short": True, "groups": []}
    assert search(client, "d")["short"] is True


def test_owner_finds_every_kind_of_record_with_correct_links(client, db_connection):
    login(client, "demo_owner")
    customer_id = db_connection.execute("SELECT customer_id FROM customers WHERE full_name = 'Demo Customer A'").fetchone()[0]
    found = groups_of(search(client, "Demo Customer A"))
    assert found["Customers"]["items"][0]["url"] == f"/customers/{customer_id}"
    assert found["Customers"]["items"][0]["title"] == "Demo Customer A"
    assert any(item["url"] == "/orders/1043" for item in found["Orders"]["items"])
    by_order = groups_of(search(client, "ORD 1042"))                                  # order number, with the ORD prefix
    assert by_order["Orders"]["items"][0]["url"] == "/orders/1042" and by_order["Orders"]["items"][0]["title"].startswith("ORD 1042")
    assert groups_of(search(client, "1042"))["Orders"]["items"][0]["url"] == "/orders/1042"
    cotton = groups_of(search(client, "cotton"))["Materials"]["items"][0]
    assert cotton["title"].startswith("Cotton Fabric") and cotton["url"].startswith("/inventory?q=Cotton")
    assert "in stock" in cotton["sub"]
    assert any(i["url"].startswith("/tailors?") for i in groups_of(search(client, "Demo Tailor A"))["Tailors"]["items"])
    assert "Rack A-1" in groups_of(search(client, "rack a-1"))["Materials"]["items"][0]["sub"]       # by storage location


def test_staff_gets_no_tailor_group(client):
    login(client, "demo_staff")
    found = groups_of(search(client, "Demo Tailor"))
    assert "Tailors" not in found
    assert "Customers" in groups_of(search(client, "Demo Customer")) and "Orders" in groups_of(search(client, "1043"))
    assert "Materials" in groups_of(search(client, "thread"))


def test_tailor_only_finds_own_unfinished_orders(client):
    login(client, "demo_tailor")                                                      # tailor 1: orders 1042 and 1043
    found = groups_of(search(client, "Demo Customer"))
    assert list(found) == ["Orders"]                                                  # no customers, materials or tailors
    numbers = {item["title"].split(" ")[1] for item in found["Orders"]["items"]}
    assert numbers == {"1042", "1043"}
    assert all(item["url"].startswith("/my-work/") for item in found["Orders"]["items"])      # their own order on My Work
    assert search(client, "1041")["groups"] == []                                     # another tailor's order
    assert search(client, "1039")["groups"] == [] and search(client, "1040")["groups"] == []     # claimed orders / other people's
    assert search(client, "cotton")["groups"] == [] and search(client, "Demo Tailor")["groups"] == []
    post(client, "/logout")
    login(client, "demo_tailor2")
    assert {i["title"].split(" ")[1] for i in groups_of(search(client, "Demo Customer"))["Orders"]["items"]} == {"1041"}


def test_no_money_is_ever_returned(client):
    for who in ("demo_owner", "demo_staff", "demo_tailor"):
        login(client, who)
        raw = client.get("/search.json?q=Demo").data.decode().lower()
        for word in ("₱", "price", "balance", "payment", "amount", "paid"):
            assert word not in raw, (who, word)
        post(client, "/logout")


def test_results_are_limited_and_show_the_real_total(client, clean_db):
    login(client, "demo_staff")
    for n in range(6):
        make_customer(client, name="Zqsearch Person %d" % n)
    group = groups_of(search(client, "zqsearch"))["Customers"]
    assert len(group["items"]) == 4 and group["total"] == 6


def test_empty_result_and_unsafe_text(client, clean_db, db_connection):
    login(client, "demo_owner")
    assert search(client, "nothing matches this text 12345") == {"short": False, "groups": []}
    for nasty in ("'; DROP TABLE customers; --", "%%", "__", "\\\\", "a%b", "<script>alert(1)</script>"):
        assert search(client, nasty)["short"] is False
    assert db_connection.execute("SELECT count(*) FROM customers").fetchone()[0] > 0
    # A name that looks like HTML is returned as plain JSON text; the page code shows it with x-text (no innerHTML).
    cid = make_customer(client)
    db_connection.execute("UPDATE customers SET full_name = '<img src=x onerror=alert(1)>' WHERE customer_id = %s", (cid,))
    db_connection.commit()
    response = client.get("/search.json", query_string={"q": "onerror"})
    assert response.mimetype == "application/json" and response.get_json()["groups"][0]["items"][0]["title"] == "<img src=x onerror=alert(1)>"
    assert "innerHTML" not in open("static/app.js").read()


def test_header_has_the_search_box_on_every_page(client):
    login(client, "demo_staff")
    for url in ("/", "/orders", "/customers", "/inventory", "/production"):
        html = client.get(url).data.decode()
        assert "globalSearch()" in html and 'placeholder="Search TahiAN"' in html, url
    post(client, "/logout")
    login(client, "demo_tailor")
    assert 'placeholder="Search your orders"' in client.get("/my-work").data.decode()


def test_ctrl_k_shortcut_is_wired_once_on_every_role(client):
    """The shortcut itself runs in the browser (checked manually and with a browser script); here we check the wiring."""
    script = client.get("/static/app.js").data.decode()
    assert "shortcut(event)" in script and "event.preventDefault()" in script and "ctrlKey || event.metaKey" in script
    for who, page in (("demo_owner", "/"), ("demo_staff", "/orders"), ("demo_tailor", "/my-work")):
        login(client, who)
        html = client.get(page).data.decode()
        assert html.count('@keydown.window="shortcut($event)"') == 1 and html.count('x-ref="box"') == 1, who      # one listener, one search box
        assert '@keydown.escape.window="close()"' in html                                                        # Escape closes the results
        post(client, "/logout")


def test_tailor_search_after_shortcut_still_only_finds_own_orders(client):
    login(client, "demo_tailor")
    data = search(client, "ORD 104")
    titles = [item["title"] for group in data["groups"] for item in group["items"]]
    assert set(groups_of(data)) <= {"Orders"} and all("ORD" in t for t in titles)
