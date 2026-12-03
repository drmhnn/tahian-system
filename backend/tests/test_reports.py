"""Reports: Owner-only access, period validation, Cash/GCash totals, claim dates and the CSV export.
Test payments are moved to dates in early 2026 (before any demo data) so other records cannot change the expected numbers."""
import csv
import io
import re
from decimal import Decimal

from conftest import login, post
from test_orders import make_customer, make_order, order_id_of
from views.reports import build_report
from datetime import date

FEB = ("2026-02-01", "2026-02-28")


def paid_order(client, db, payments, customer_id=None, order_date="2026-01-05"):
    """An order of 1000 with the payments [(amount, method, 'YYYY-MM-DD'), ...] recorded on those dates."""
    first = payments[0]
    oid = order_id_of(make_order(client, customer_id or make_customer(client), total_price="1000", down_payment=str(first[0]), payment_method=first[1]))
    for amount, method, _ in payments[1:]:
        post(client, f"/orders/{oid}/payments", {"amount": str(amount), "payment_method": method})
    db.execute("UPDATE orders SET order_date = %s, due_date = %s WHERE order_id = %s", (order_date, order_date, oid))
    ids = [row[0] for row in db.execute("SELECT payment_id FROM payments WHERE order_id = %s ORDER BY payment_id", (oid,)).fetchall()]
    for payment_id, (_, _, day) in zip(ids, payments):
        db.execute("UPDATE payments SET payment_date = %s WHERE payment_id = %s", (day, payment_id))
    db.commit()
    return oid


def report_for(app, start, end):
    with app.test_request_context():
        return build_report(date.fromisoformat(start), date.fromisoformat(end))


def custom(start, end, path="/reports"):
    return f"{path}?range=custom&start={start}&end={end}"


def test_reports_are_owner_only_including_csv(client):
    assert client.get("/reports").status_code == 302                      # not signed in -> login page
    assert client.get("/reports/export.csv").status_code == 302
    for who in ("demo_staff", "demo_tailor"):
        login(client, who)
        assert client.get("/reports").status_code == 403, who
        assert client.get("/reports/export.csv").status_code == 403, who
        post(client, "/logout")
    login(client, "demo_owner")
    assert client.get("/reports").status_code == 200
    assert client.get("/reports/export.csv").status_code == 200


def test_period_validation(client):
    login(client, "demo_owner")
    bad = ["range=custom", "range=custom&start=2026-02-01", "range=custom&start=abc&end=2026-02-02",
           "range=custom&start=2026-02-10&end=2026-02-01",             # start after end
           "range=custom&start=2026-02-01&end=2027-12-31",             # end in the future (today is 2026-10-28)
           "range=custom&start=2026-01-01&end=2026-06-30"]             # more than 92 days
    for query in bad:
        page = client.get("/reports?" + query)
        assert page.status_code == 200 and b"Showing Last 7 Days instead" in page.data, query
        assert client.get("/reports/export.csv?" + query).status_code == 400, query
    assert b"Showing Last 7 Days instead" not in client.get("/reports?range=custom&start=2026-02-01&end=2026-02-28").data
    assert client.get("/reports?range=nonsense").status_code == 200                   # unknown period -> default
    for key in ("today", "week", "month"):
        assert client.get(f"/reports?range={key}").status_code == 200


def test_cash_gcash_totals_count_every_payment_once(app, client, clean_db, db_connection):
    login(client, "demo_owner")
    # one order with a down payment, a partial payment and the final payment
    paid_order(client, db_connection, [(300, "Cash", "2026-02-10"), (200, "GCash", "2026-02-12"), (500, "Cash", "2026-02-20")])
    paid_order(client, db_connection, [(1000, "GCash", "2026-02-12")])
    whole = report_for(app, *FEB)["money"]
    assert (whole["cash"], whole["gcash"], whole["total"], whole["count"]) == (Decimal("800"), Decimal("1200"), Decimal("2000"), 4)
    assert whole["total"] == whole["cash"] + whole["gcash"]
    first_days = report_for(app, "2026-02-10", "2026-02-12")["money"]                 # both ends of the period are included
    assert (first_days["cash"], first_days["gcash"], first_days["count"]) == (Decimal("300"), Decimal("1200"), 3)
    assert report_for(app, "2026-02-13", "2026-02-19")["money"]["total"] == 0          # a quiet week
    html = client.get(custom(*FEB)).data.decode()
    assert "₱800.00" in html and "₱1,200.00" in html and "₱2,000.00" in html
    assert "Received from 4 payments" in html


def test_order_created_earlier_and_paid_in_the_period_counts_in_the_payment_month(app, client, clean_db, db_connection):
    login(client, "demo_owner")
    paid_order(client, db_connection, [(400, "Cash", "2026-03-15")], order_date="2026-01-05")
    assert report_for(app, "2026-03-01", "2026-03-31")["money"]["total"] == Decimal("400")
    assert report_for(app, "2026-01-01", "2026-01-31")["money"]["total"] == 0           # the order date does not matter


def test_claimed_orders_use_the_claim_date_not_the_payment_date(app, client, clean_db, db_connection):
    login(client, "demo_owner")
    oid = paid_order(client, db_connection, [(1000, "Cash", "2026-02-10")])             # fully paid in February
    post(client, f"/orders/{oid}/stage", {"new_stage": "ready", "expected_stage": "in_progress"})
    post(client, f"/orders/{oid}/stage", {"new_stage": "claimed", "expected_stage": "ready"})
    db_connection.execute("UPDATE orders SET claimed_date = '2026-03-05' WHERE order_id = %s", (oid,))
    db_connection.commit()
    march, february = report_for(app, "2026-03-01", "2026-03-31"), report_for(app, *FEB)
    assert [o["order_id"] for o in march["claimed"]] == [oid] and march["money"]["total"] == 0        # claimed in March, paid earlier
    assert february["claimed"] == [] and february["money"]["total"] == Decimal("1000")
    assert [(g["garment"], g["n"], g["percent"]) for g in march["by_garment"]] == [("Polo", 1, 100)]
    assert sum(day["count"] for day in march["days"]) == 1 and len(march["days"]) == 31
    # un-claiming removes it from the report again
    post(client, f"/orders/{oid}/stage", {"new_stage": "ready", "expected_stage": "claimed"})
    assert report_for(app, "2026-03-01", "2026-03-31")["claimed"] == []


def test_partially_paid_order_counts_the_money_and_shows_the_balance(app, client, clean_db, db_connection):
    login(client, "demo_owner")
    before = report_for(app, *FEB)["owing"]
    paid_order(client, db_connection, [(250, "Cash", "2026-02-02")])
    after = report_for(app, *FEB)
    assert after["money"]["total"] == Decimal("250")
    assert after["owing"]["total"] - before["total"] == Decimal("750") and after["owing"]["orders"] == before["orders"] + 1


def test_empty_period_shows_zeroes_and_messages(client):
    login(client, "demo_owner")
    html = client.get(custom("2025-01-01", "2025-01-03")).data.decode()
    assert "₱0.00" in html and "No payments recorded in this period" in html and "No claimed orders recorded in this period" in html
    assert "No claimed orders to rank" in html
    rows = list(csv.reader(io.StringIO(client.get(custom("2025-01-01", "2025-01-03", "/reports/export.csv")).data.decode("utf-8-sig"))))
    flat = [cell for row in rows for cell in row]
    assert "No payments recorded in this period" in flat and "No claimed orders in this period" in flat
    assert ["Total Collected (PHP)", "0.00"] in rows
    one_day = client.get(custom("2025-01-01", "2025-01-01")).data.decode()           # a one-day period works too
    assert "Claimed Today" in one_day


def test_today_preset_uses_the_business_date(app, client, clean_db, db_connection):
    login(client, "demo_owner")
    before = report_for(app, "2026-10-28", "2026-10-28")["money"]["total"]           # DEMO_DATE is 2026-10-28 in the tests
    oid = order_id_of(make_order(client, make_customer(client), total_price="1000", down_payment="123", payment_method="GCash"))
    assert report_for(app, "2026-10-28", "2026-10-28")["money"]["total"] == before + 123
    assert "₱" in client.get("/reports?range=today").data.decode() and "Claimed Today" in client.get("/reports?range=today").data.decode()
    assert oid


def test_csv_matches_the_screen_and_is_correctly_formatted(app, client, clean_db, db_connection):
    login(client, "demo_owner")
    paid_order(client, db_connection, [(300, "Cash", "2026-02-10"), (700, "GCash", "2026-02-11")])
    response = client.get(custom(*FEB, "/reports/export.csv"))
    assert response.status_code == 200 and response.mimetype == "text/csv"
    assert response.headers["Content-Disposition"] == 'attachment; filename="tahian-report-custom-2026-02-01-to-2026-02-28.csv"'
    assert client.get("/reports/export.csv?range=week").headers["Content-Disposition"].startswith('attachment; filename="tahian-report-last-7-days-2026-10-22-to-2026-10-28')
    raw = response.data.decode("utf-8")
    assert raw.startswith("﻿") and "\r\n" in raw                                    # Excel-friendly: BOM + CRLF
    rows = list(csv.reader(io.StringIO(raw.lstrip("﻿"))))
    figure = lambda label: next(row[1] for row in rows if row and row[0] == label)
    assert figure("Total Collected (PHP)") == "1000.00" and figure("Cash Received (PHP)") == "300.00" and figure("GCash Received (PHP)") == "700.00"
    assert figure("Number of payments") == "2"
    start = rows.index(["Payment date", "Order number", "Customer", "Payment type", "Method", "Amount (PHP)"])
    payments = rows[start + 1:start + 3]
    assert [p[0] for p in payments] == ["2026-02-11", "2026-02-10"]                      # newest first, ISO dates
    assert [p[4:] for p in payments] == [["GCash", "700.00"], ["Cash", "300.00"]]
    assert payments[1][3] == "Down payment" and payments[0][3] == "Full payment"
    assert Decimal(figure("Total Collected (PHP)")) == sum(Decimal(p[5]) for p in rows[start + 1:start + 3])
    page = client.get(custom(*FEB)).data.decode()                                         # the screen shows the same total
    assert "₱1,000.00" in page
    days = rows[rows.index(["Date", "Day", "Claimed Orders"]) + 1:]
    assert days[0] == ["2026-02-01", "Sun", "0"] and days[27][0] == "2026-02-28"


def test_csv_escapes_values_and_blocks_spreadsheet_formulas(client, clean_db, db_connection):
    login(client, "demo_owner")
    names = ['=HYPERLINK("http://bad.example","click")', "+SUM(1+1)", "-2+3", "@cmd", 'Comma, "Quote" Name']
    for i, name in enumerate(names):
        cid = make_customer(client)
        db_connection.execute("UPDATE customers SET full_name = %s WHERE customer_id = %s", (name, cid))
        db_connection.commit()
        paid_order(client, db_connection, [(100 + i, "Cash", "2026-02-15")], customer_id=cid)
    raw = client.get(custom(*FEB, "/reports/export.csv")).data.decode("utf-8").lstrip("﻿")
    rows = list(csv.reader(io.StringIO(raw)))
    customers = {row[2] for row in rows if len(row) == 6 and row[0] == "2026-02-15"}
    assert customers == {"'" + names[0], "'" + names[1], "'" + names[2], "'" + names[3], names[4]}      # formulas neutralised, normal text untouched
    assert not any(cell[:1] in "=+-@" for row in rows for cell in row[2:3] if cell)
    # the quotes and the comma in the last name survive the round trip
    assert 'Comma, "Quote" Name' in customers
