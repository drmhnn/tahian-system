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


def test_demo_date_indicator_only_in_demo_mode_and_without_setup_instructions(app, client):
    login(client, "demo_staff")
    text = page_text(client)
    assert "Demo data · October 28, 2026" in text and "DEMO_DATE" not in text
    app.config["DEMO_DATE"] = ""
    text = page_text(client)
    assert "Demo data" not in text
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


def test_ready_for_pickup_entries_open_their_own_order(client):
    login(client, "demo_staff")
    html = client.get("/").data.decode()
    section = html.split("ready to collect")[1]
    assert 'href="/orders/1041"' in section and 'href="/orders"' not in section.split("Dates shown are promised")[0]
    assert 'href="/orders?stage=ready"' in html                                        # the summary card still opens the list


def test_dashboard_order_rows_are_clickable_and_keep_the_id_link(client):
    login(client, "demo_owner")
    html = client.get("/").data.decode()
    assert 'data-href="/orders/1043"' in html and "cursor-pointer" in html
    assert 'aria-label="Open order 1043 for' in html                                  # keyboard users keep the link
    assert 'href="/orders"' in html                                                    # "View all" still opens the Orders page
    assert "onclick=" not in html                                                      # one shared handler in app.js, not one per table


def test_dashboard_cards_open_the_right_pages(client):
    login(client, "demo_staff")
    html = client.get("/").data.decode()
    assert 'href="/inventory?low=1"' in html                                             # the Inventory page reads low=1
    assert 'href="/orders/new"' in html                                                  # Create Order opens the form
