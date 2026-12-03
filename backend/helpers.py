"""Small shared helpers: business dates, money text, due-date states, navigation."""
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import segno
from flask import current_app

SHOP_TIMEZONE = ZoneInfo("Asia/Manila")


def business_today():
    """Today's date at the shop. Uses DEMO_DATE only when it is set in the settings."""
    demo_date = current_app.config.get("DEMO_DATE")
    if demo_date:
        return date.fromisoformat(demo_date)
    return datetime.now(SHOP_TIMEZONE).date()


def peso(amount):
    """Decimal('1300') -> '₱1,300.00'"""
    if amount is None:
        return ""
    return "₱{:,.2f}".format(Decimal(amount))


def short_date(value, with_year=False):
    """date(2026, 10, 28) -> 'Oct 28' (or 'Oct 28, 2026')"""
    if value is None:
        return "—"
    text = value.strftime("%b ") + str(value.day)
    if with_year:
        text += ", " + str(value.year)
    return text


def initials(name):
    """'Demo Customer A' -> 'DC' (first letters of the first two words)"""
    words = (name or "").split()
    return "".join(word[0] for word in words[:2]).upper()


def due_state(due_date, today):
    """Return 'overdue', 'today' or 'upcoming' for an order that is still open."""
    if due_date is None:
        return "upcoming"
    if due_date < today:
        return "overdue"
    if due_date == today:
        return "today"
    return "upcoming"


def late_text(due_date, today):
    """'3 days late' for an overdue order."""
    days = (today - due_date).days
    return str(days) + (" day late" if days == 1 else " days late")


# The three production stages (the only ones that exist): In Progress -> Ready for Pickup -> Claimed.
STAGE_LABELS = {
    "in_progress": "In Progress",
    "ready": "Ready for Pickup",
    "claimed": "Claimed",
}


# The sidebar. "roles" says who sees each link; "prefix" marks the link as the current
# page when the page's endpoint name starts with it. Routes also check roles on their own.
NAV_ITEMS = [
    {"endpoint": "dashboard.index", "label": "Dashboard", "icon": "home", "roles": ("owner", "staff"), "prefix": ("dashboard.",)},
    {"endpoint": "orders.index", "label": "Orders", "icon": "clipboard-list", "roles": ("owner", "staff"), "prefix": ("orders.",)},
    {"endpoint": "kanban.index", "label": "Production Kanban", "icon": "kanban", "roles": ("owner", "staff"), "prefix": ("kanban.",)},
    {"endpoint": "customers.index", "label": "Customers", "icon": "users", "roles": ("owner", "staff"), "prefix": ("customers.",)},
    {"endpoint": "inventory.index", "label": "Inventory", "icon": "box", "roles": ("owner", "staff"), "prefix": ("inventory.",)},
    {"endpoint": "reports.index", "label": "Reports", "icon": "bar-chart-3", "roles": ("owner",), "prefix": ("reports.",)},
    {"endpoint": "tailors.index", "label": "Manage Tailors", "icon": "users-round", "roles": ("owner",), "prefix": ("tailors.",)},
    {"endpoint": "tailor_work.index", "label": "My Work", "icon": "scissors", "roles": ("tailor",), "prefix": ("tailor_work.",)},
]


def nav_items_for(role):
    return [item for item in NAV_ITEMS if role in item["roles"]]


def home_endpoint_for(role):
    """The first page a user sees after signing in."""
    return "tailor_work.index" if role == "tailor" else "dashboard.index"


def inches(value):
    """17.00 -> '17', 17.50 -> '17.5'. Empty for None."""
    if value is None:
        return ""
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def cust_id(number):
    """12 -> 'C-0012' (the customer code shown on screen)."""
    return "C-%04d" % number


def stock_status(quantity, minimum):
    """'out' when nothing is left, 'low' at or below the minimum, otherwise 'in'."""
    if quantity <= 0:
        return "out"
    if quantity <= minimum:
        return "low"
    return "in"


def qr_svg(text):
    """A QR code for the text, as inline SVG markup for the job slip. segno does the encoding."""
    return segno.make_qr(text, error="m").svg_inline(scale=4, border=2, dark="#181818", light="#ffffff")
