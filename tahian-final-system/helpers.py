"""Small shared helpers: the business date, text formats for the templates, the sidebar and the QR code."""
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import segno
from flask import current_app

STAGE_LABELS = {"in_progress": "In Progress", "ready": "Ready for Pickup", "claimed": "Claimed"}
PAYMENT_KIND_LABELS = {"down_payment": "Down payment", "partial": "Additional payment", "full": "Full payment"}

# The sidebar links and which roles see them. The pages check roles themselves too.
NAV_ITEMS = [
    {"endpoint": "dashboard.index", "label": "Dashboard", "icon": "home", "roles": ("owner", "staff")},
    {"endpoint": "orders.index", "label": "Orders", "icon": "clipboard-list", "roles": ("owner", "staff")},
    {"endpoint": "kanban.index", "label": "Production Kanban", "icon": "kanban", "roles": ("owner", "staff")},
    {"endpoint": "customers.index", "label": "Customers", "icon": "users", "roles": ("owner", "staff")},
    {"endpoint": "inventory.index", "label": "Inventory", "icon": "box", "roles": ("owner", "staff")},
    {"endpoint": "reports.index", "label": "Reports", "icon": "bar-chart-3", "roles": ("owner",)},
    {"endpoint": "tailors.index", "label": "Manage Tailors", "icon": "users-round", "roles": ("owner",)},
    {"endpoint": "tailor_work.index", "label": "My Work", "icon": "scissors", "roles": ("tailor",)},
]


def business_today():
    """Today's date in Manila, or the fixed DEMO_DATE when one is set (demonstration data only)."""
    if current_app.config["DEMO_DATE"]:
        return date.fromisoformat(current_app.config["DEMO_DATE"])
    return datetime.now(ZoneInfo("Asia/Manila")).date()


def home_endpoint_for(role):
    return "tailor_work.index" if role == "tailor" else "dashboard.index"


def due_state(due_date, today):
    if due_date is None or due_date > today:
        return "upcoming"
    return "today" if due_date == today else "overdue"


def late_text(due_date, today):
    days = (today - due_date).days
    return "%d day%s late" % (days, "" if days == 1 else "s")


def stock_status(quantity, minimum):
    if quantity <= 0:
        return "out"
    return "low" if quantity <= minimum else "in"


def peso(amount):
    return "" if amount is None else "₱{:,.2f}".format(Decimal(amount))


def short_date(value, with_year=False):
    if value is None:
        return "—"
    return value.strftime("%b ") + str(value.day) + (", " + str(value.year) if with_year else "")


def initials(name):
    return "".join(word[0] for word in (name or "").split()[:2]).upper()


def inches(value):
    """17.00 -> '17' and 17.50 -> '17.5'."""
    if value is None:
        return ""
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def cust_id(number):
    return "C-%04d" % number


def format_mobile(mobile):
    """09171234567 -> 0917 123 4567"""
    if mobile and len(mobile) == 11:
        return mobile[:4] + " " + mobile[4:7] + " " + mobile[7:]
    return mobile or ""


def qr_svg(text):
    return segno.make_qr(text, error="m").svg_inline(scale=4, border=2, dark="#181818", light="#ffffff")
