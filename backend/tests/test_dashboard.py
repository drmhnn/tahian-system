"""Dashboard figures against the demo data (business date fixed to 2026-10-28 by conftest)."""
import re

from conftest import login


def page_text(client):
    html = client.get("/").data.decode()
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_dashboard_counts_match_the_verified_database(client):
    login(client, "demo_owner")
    text = page_text(client)
    assert "2 in progress · 1 ready" in text
    assert re.search(r"Due Today\s+3\s+0 overdue", text)
    assert re.search(r"Ready for Pickup\s+1\s+All fully paid", text)
    assert re.search(r"Low Stock Materials\s+4\s+3 low · 1 out of stock", text)


def test_dashboard_recent_orders_show_balance_from_payments(client):
    login(client, "demo_owner")
    text = page_text(client)
    assert "ORD 1043" in text and "₱1,300.00 remaining" in text   # 2800 - 1500
    assert "ORD 1042" in text and "₱1,500.00 remaining" in text   # nothing paid yet
    assert "Rush" in text                                          # 1042 is a rush order
    assert "Demo Tailor A" in text


def test_dashboard_shows_the_demo_date_banner_only_in_demo_mode(app, client):
    login(client, "demo_staff")
    assert "Demonstration date mode" in page_text(client)
    app.config["DEMO_DATE"] = ""
    text = page_text(client)
    assert "Demonstration date mode" not in text
    # With the real date (after October 2026) the 3 active demo orders are all overdue.
    assert re.search(r"Due Today\s+0\s+3 overdue", text)


def test_tailor_sees_only_own_orders(client):
    login(client, "demo_tailor")          # Demo Tailor A: orders 1042 and 1043
    html = client.get("/my-work").data.decode()
    assert "ORD 1042" in html and "ORD 1043" in html
    assert "ORD 1041" not in html and "ORD 1040" not in html
    assert "Rush" in html


def test_second_tailor_sees_different_orders(client):
    login(client, "demo_tailor2")         # Demo Tailor B: order 1041 only (1040 is claimed)
    html = client.get("/my-work").data.decode()
    assert "ORD 1041" in html and "ORD 1042" not in html and "ORD 1043" not in html
