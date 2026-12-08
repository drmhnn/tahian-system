"""Reports (Owner only). The page and the CSV both use build_report(), so they always show the same numbers.
Money received comes from the payments table (each payment counts once, on its payment date); claimed orders are
counted on their claim date. Both ends of a period are included."""
import csv
import io
import math
from collections import Counter
from datetime import date, timedelta

from flask import Blueprint, Response, abort, render_template, request, url_for

from db import query_all, query_one
from helpers import PAYMENT_KIND_LABELS, business_today
from security import roles_required

bp = Blueprint("reports", __name__)

# key -> (button text, number of days ending today)
PRESETS = {"today": ("Today", 1), "week": ("Last 7 Days", 7), "month": ("Last 30 Days", 30)}
MAX_CUSTOM_DAYS = 92          # keeps the daily chart readable
SCREEN_PAYMENT_ROWS = 50      # the page shows the newest 50 payments; the CSV has all of them


def read_period():
    """The period from the address (?range=today|week|month|custom&start=...&end=...). Returns (period, error message).
    A wrong custom period gives a message and the default period, Last 7 Days."""
    today = business_today()
    key = request.args.get("range", "week")
    error = None
    if key == "custom":
        try:
            start, end = date.fromisoformat(request.args.get("start", "")), date.fromisoformat(request.args.get("end", ""))
        except ValueError:
            error = "Enter a valid start date and end date."
        else:
            if start > end:
                error = "The start date cannot be after the end date."
            elif end > today:
                error = "The end date cannot be in the future."
            elif (end - start).days + 1 > MAX_CUSTOM_DAYS:
                error = "Choose a period of %d days or fewer." % MAX_CUSTOM_DAYS
            else:
                return {"key": "custom", "label": "Custom", "start": start, "end": end}, None
    if key not in PRESETS:
        key = "week"
    label, days = PRESETS[key]
    return {"key": key, "label": label, "start": today - timedelta(days=days - 1), "end": today}, error


def build_report(start, end):
    """Every number on the Reports page, for the days start..end (both included)."""
    # Money received: one row per payment, so a partial or second payment is counted once.
    payments = query_all(
        """SELECT p.payment_date, p.order_id, c.full_name AS customer, p.payment_kind, p.payment_method, p.amount
           FROM payments p JOIN orders o ON o.order_id = p.order_id JOIN customers c ON c.customer_id = o.customer_id
           WHERE p.payment_date BETWEEN %s AND %s ORDER BY p.payment_date DESC, p.payment_id DESC""", (start, end))
    money = {"cash": 0, "gcash": 0, "cash_count": 0, "gcash_count": 0}
    for payment in payments:
        method = payment["payment_method"].lower()          # 'cash' or 'gcash'
        money[method] += payment["amount"]
        money[method + "_count"] += 1
    money["total"] = money["cash"] + money["gcash"]
    money["count"] = len(payments)

    # Claimed orders: counted on the day they were claimed (an order paid long before still counts here).
    claimed = query_all(
        """SELECT o.order_id, o.claimed_date, o.garment_type, c.full_name AS customer
           FROM orders o JOIN customers c ON c.customer_id = o.customer_id
           WHERE o.stage = 'claimed' AND o.claimed_date BETWEEN %s AND %s ORDER BY o.claimed_date DESC, o.order_id DESC""", (start, end))

    # One entry per day (days with no claims too) for the chart.
    per_day = Counter(order["claimed_date"] for order in claimed)
    days = []
    for i in range((end - start).days + 1):
        day = start + timedelta(days=i)
        days.append({"date": day, "count": per_day[day]})
    # The axis uses whole numbers: the top is the next step above the busiest day.
    busiest = max([1] + [day["count"] for day in days])
    step = next((s for s in (1, 2, 5, 10, 20, 50) if busiest / s <= 5), 100)
    top = max(math.ceil(busiest / step) * step, 4 if step == 1 else 0)
    for i, day in enumerate(days):
        day["height"] = "%.1f%%" % (day["count"] / top * 100) if day["count"] else "2px"
        day["show_label"] = len(days) <= 7 or (len(days) - 1 - i) % 7 == 0       # long periods: label every 7th day
    chart = {"top": top, "ticks": list(range(0, top + 1, step)), "daily": len(days) <= 7}

    # Garments ranked by number of CLAIMED ORDERS (an order of 30 uniforms counts once).
    per_garment = Counter(order["garment_type"] for order in claimed)
    by_garment = [{"garment": garment, "n": n, "percent": round(n * 100 / len(claimed))}
                  for garment, n in sorted(per_garment.items(), key=lambda item: (-item[1], item[0]))]

    # What is still owed right now, on all orders (not money collected in the period).
    owing = query_one(
        """SELECT count(*) AS orders, coalesce(sum(balance), 0) AS total FROM (
               SELECT o.total_price - coalesce(sum(p.amount), 0) AS balance
               FROM orders o LEFT JOIN payments p ON p.order_id = o.order_id GROUP BY o.order_id) b
           WHERE balance > 0""")
    return {"start": start, "end": end, "money": money, "payments": payments, "claimed": claimed, "days": days, "chart": chart,
            "by_garment": by_garment, "owing": owing}


@bp.route("/reports")
@roles_required("owner")
def index():
    period, error = read_period()
    report = build_report(period["start"], period["end"])
    export_args = {"range": period["key"]}
    if period["key"] == "custom":
        export_args.update(start=period["start"], end=period["end"])
    return render_template(
        "reports.html", period=period, error=error, report=report, presets=PRESETS, shown_payments=report["payments"][:SCREEN_PAYMENT_ROWS],
        screen_rows=SCREEN_PAYMENT_ROWS, today=business_today(), max_days=MAX_CUSTOM_DAYS, export_url=url_for("reports.export", **export_args))


def safe_cell(text):
    """Text typed by people (customer and garment names) could start with = + - or @, which a spreadsheet would run as a formula.
    A leading apostrophe makes the spreadsheet show it as plain text."""
    text = str(text)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def money_text(amount):
    return "%.2f" % amount           # always 2 decimals, e.g. 1300.00


@bp.route("/reports/export.csv")
@roles_required("owner")
def export():
    period, error = read_period()
    if error:
        abort(400, error)
    report = build_report(period["start"], period["end"])
    money, owing = report["money"], report["owing"]
    rows = [
        ["TahiAN Sales and Production Report"],
        ["Period", period["label"]],
        ["Date range", "%s to %s (both days included)" % (period["start"], period["end"])],
        [],
        ["MONEY RECEIVED IN THIS PERIOD"],
        ["Total Collected (PHP)", money_text(money["total"])],
        ["Cash Received (PHP)", money_text(money["cash"])],
        ["GCash Received (PHP)", money_text(money["gcash"])],
        ["Number of payments", money["count"]],
        [],
        ["PRODUCTION IN THIS PERIOD"],
        ["Claimed Orders", len(report["claimed"])],
        [],
        ["CLAIMED ORDERS PER DAY"],
        ["Date", "Day", "Claimed Orders"],
    ]
    rows += [[day["date"], day["date"].strftime("%a"), day["count"]] for day in report["days"]]
    rows += [[], ["CLAIMED ORDERS BY GARMENT (orders, not garment quantities)"], ["Garment", "Claimed Orders", "Share of claimed orders (%)"]]
    rows += [[safe_cell(g["garment"]), g["n"], g["percent"]] for g in report["by_garment"]] or [["No claimed orders in this period"]]
    rows += [[], ["PAYMENTS RECEIVED IN THIS PERIOD"], ["Payment date", "Order number", "Customer", "Payment type", "Method", "Amount (PHP)"]]
    rows += [[p["payment_date"], p["order_id"], safe_cell(p["customer"]), PAYMENT_KIND_LABELS[p["payment_kind"]], p["payment_method"], money_text(p["amount"])]
             for p in report["payments"]] or [["No payments recorded in this period"]]
    rows += [[], ["CLAIMED ORDERS IN THIS PERIOD"], ["Claim date", "Order number", "Customer", "Garment"]]
    rows += [[o["claimed_date"], o["order_id"], safe_cell(o["customer"]), safe_cell(o["garment_type"])] for o in report["claimed"]] \
        or [["No claimed orders in this period"]]
    rows += [[], ["CURRENT OUTSTANDING BALANCES (all orders right now, not money collected in this period)"],
             ["Total balance still to collect (PHP)", money_text(owing["total"])], ["Orders with a balance", owing["orders"]]]

    text = io.StringIO()
    csv.writer(text).writerows(rows)              # the csv module adds quotes where needed and ends rows with \r\n
    name = "tahian-report-%s-%s-to-%s.csv" % (period["label"].lower().replace(" ", "-"), period["start"], period["end"])
    # The BOM at the start tells Excel the file is UTF-8, so names with accents display correctly.
    return Response("﻿" + text.getvalue(), mimetype="text/csv", headers={"Content-Disposition": 'attachment; filename="%s"' % name})
