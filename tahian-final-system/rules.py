"""Input checks. Each check_* function takes the submitted form and returns (clean values, errors),
where errors is {field name: message} and an empty dict means everything is valid."""
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

MAX_MONEY = Decimal("9999999.99")
CUSTOMER_TYPES = ("Individual", "Bulk")
PAYMENT_METHODS = ("Cash", "GCash")

# Measurement fields: (database column, label). Numbers are in inches.
UPPER_FIELDS = [("shoulder", "Shoulder"), ("chest", "Chest"), ("length", "Length"), ("sleeve", "Sleeve")]
LOWER_FIELDS = [("waist", "Waist"), ("hips", "Hip"), ("pants_length", "Length"), ("inseam", "Inseam")]
ALL_COLUMNS = [column for column, label in UPPER_FIELDS + LOWER_FIELDS]
GARMENTS = {"School Uniform": "upper", "Barong": "upper", "Polo": "upper", "Pants": "lower", "Dress": "upper"}
CUSTOM_GARMENT = "Other / Custom"
CATEGORY_TITLES = {"upper": "Upper body", "lower": "Lower body", "both": "Upper and lower body"}

MATERIAL_CATEGORIES = {"Fabric": "Fabrics", "Thread": "Threads", "Hardware": "Hardware / Notions"}
UNITS = {"m": "Meters", "pcs": "Pieces", "spools": "Spools"}
WHOLE_NUMBER_UNITS = ("pcs", "spools")
# An adjustment's reason must fit its direction (stock going up or down).
ADJUST_REASONS = {
    "increase": ("Restock / Purchase", "Returned material", "Stock correction", "Other"),
    "decrease": ("Material used", "Damaged material", "Missing material", "Stock correction", "Other"),
}
MAX_STOCK = Decimal("100000")


def clean_text(value):
    """'  Ana   Cruz ' -> 'Ana Cruz'"""
    return " ".join((value or "").split())


def parse_id(text):
    """A whole number typed in a form or address (at most 9 digits, so it fits PostgreSQL's integer), or None."""
    text = (text or "").strip()
    return int(text) if re.fullmatch(r"[0-9]{1,9}", text) else None


def clean_mobile(text):
    """Spaces, dashes and brackets removed: '0917 123-4567' -> '09171234567'."""
    return re.sub(r"[\s\-()]", "", text or "")


def is_mobile(text):
    return re.fullmatch(r"09\d{9}", text) is not None


def parse_decimal(text, places=2):
    """Typed text -> Decimal (never a float), or None when it is not a plain number with at most `places` decimals."""
    text = (text or "").strip().replace(",", "")
    if not re.fullmatch(r"\d+(\.\d+)?", text):
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    if -number.as_tuple().exponent > places:
        return None
    return number.quantize(Decimal(1).scaleb(-places))


def parse_money(text):
    amount = parse_decimal(text, 2)
    if amount is None or amount <= 0 or amount > MAX_MONEY:
        return None
    return amount


def check_customer(form):
    errors = {}
    name = clean_text(form.get("name"))
    mobile = clean_mobile(form.get("mobile"))
    customer_type = form.get("customer_type", "Individual")
    if not name:
        errors["name"] = "Enter the customer's name."
    elif len(name) > 80:
        errors["name"] = "Keep the name to 80 characters or fewer."
    if not is_mobile(mobile):
        errors["mobile"] = "Enter 11 digits starting with 09, for example 0917 123 4567."
    if customer_type not in CUSTOMER_TYPES:
        errors["customer_type"] = "Choose Individual or Bulk."
    return {"name": name, "mobile": mobile, "customer_type": customer_type}, errors


def fields_for(category):
    """The measurement fields of 'upper', 'lower' or 'both'. With both, the two Length boxes get different labels."""
    if category == "upper":
        return UPPER_FIELDS
    if category == "lower":
        return LOWER_FIELDS
    upper = [(c, "Top length" if c == "length" else label) for c, label in UPPER_FIELDS]
    lower = [(c, "Pants length" if c == "pants_length" else label) for c, label in LOWER_FIELDS]
    return upper + lower


def check_garment(form):
    """Returns (garment name, measurement category, errors). 'Other / Custom' needs a typed name and a category."""
    errors = {}
    garment = form.get("garment_type", "")
    category = GARMENTS.get(garment, "upper")
    if garment == CUSTOM_GARMENT:
        garment = clean_text(form.get("custom_garment"))
        category = form.get("custom_category", "")
        if not garment:
            errors["custom_garment"] = "Type the garment name."
        elif len(garment) > 100:
            errors["custom_garment"] = "Keep the garment name to 100 characters or fewer."
        if category not in CATEGORY_TITLES:
            errors["custom_category"] = "Choose which measurements this garment needs."
    elif garment not in GARMENTS:
        errors["garment_type"] = "Choose a garment type."
    return garment, category, errors


def check_measurements(form, category, required):
    """Reads the boxes m_shoulder, m_chest ... With required=False (Bulk customers) they may all stay empty."""
    fields = fields_for(category)
    if not required and not any(form.get("m_" + column, "").strip() for column, label in fields):
        return {}, {}
    values, errors = {}, {}
    for column, label in fields:
        number = parse_decimal(form.get("m_" + column), 2)
        if not form.get("m_" + column, "").strip():
            errors["m_" + column] = "Enter the " + label.lower() + "."
        elif number is None or number <= 0 or number > 100:
            errors["m_" + column] = label + " must be a number from 0.01 to 100."
        else:
            values[column] = number
    return values, errors


def check_order(form, today):
    errors = {}
    quantity = parse_id(form.get("quantity"))
    if quantity is None or not 1 <= quantity <= 10000:
        errors["quantity"] = "Quantity must be a whole number from 1 to 10000."
        quantity = 1

    total = parse_money(form.get("total_price"))
    if total is None:
        errors["total_price"] = "Enter the total price (more than zero)."

    try:
        due_date = date.fromisoformat(form.get("due_date", "").strip())
    except ValueError:
        due_date = None
        errors["due_date"] = "Choose the promised pickup date."
    if due_date is not None and due_date < today:
        errors["due_date"] = "The pickup date cannot be earlier than today (the order date)."
    elif due_date is not None and due_date > today + timedelta(days=366):
        errors["due_date"] = "Choose a pickup date within one year."

    notes = (form.get("design_notes") or "").strip()
    if len(notes) > 500:
        errors["design_notes"] = "Keep the notes to 500 characters or fewer."

    # An empty tailor choice means "Leave unassigned".
    tailor_id = parse_id(form.get("tailor_id"))
    if form.get("tailor_id", "").strip() and tailor_id is None:
        errors["tailor_id"] = "Choose a tailor or Leave unassigned."

    clean = {"quantity": quantity, "total_price": total, "due_date": due_date, "design_notes": notes,
             "tailor_id": tailor_id, "is_rush": form.get("is_rush") == "on"}
    return clean, errors


def check_down_payment(form, total):
    """The optional down payment on Create Order. Returns (amount or None, method, errors)."""
    text = form.get("down_payment", "").strip()
    method = form.get("payment_method", "Cash")
    errors = {}
    if not text:
        return None, method, errors
    amount = parse_money(text)
    if amount is None:
        errors["down_payment"] = "Enter an amount more than zero, or leave it empty."
    elif total is not None and amount > total:
        errors["down_payment"] = "The down payment cannot be more than the total price."
    if method not in PAYMENT_METHODS:
        errors["payment_method"] = "Choose Cash or GCash."
    return amount, method, errors


def like_pattern(text):
    """'%text%' for a LIKE search, where a typed % or _ means itself (not 'anything')."""
    return "%" + text.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def check_tailor(form):
    errors = {}
    name = clean_text(form.get("name"))
    if len(name) < 2:
        errors["name"] = "Full name must be at least 2 characters."
    elif len(name) > 60:
        errors["name"] = "Full name must be 60 characters or fewer."
    contact = clean_mobile(form.get("contact"))
    if contact and not is_mobile(contact):
        errors["contact"] = "Enter an 11-digit mobile number starting with 09, e.g. 09171234567."
    user_id = parse_id(form.get("user_id"))
    if form.get("user_id", "").strip() and user_id is None:
        errors["user_id"] = "Choose a login account from the list."
    return {"name": name, "contact": contact or None, "user_id": user_id}, errors


def parse_quantity(text, unit):
    """A stock amount. Returns (number, error message). Meters allow 2 decimals; pieces and spools must be whole."""
    text = (text or "").strip()
    if text == "":
        return None, "Enter a quantity. Use 0 if there is none."
    if unit in WHOLE_NUMBER_UNITS and not re.fullmatch(r"\d{1,6}", text):
        return None, "Use a whole number for this unit."
    number = parse_decimal(text, 2)
    if number is None:
        return None, "Enter a number such as 12 or 12.5."
    if number > MAX_STOCK:
        return None, "The quantity cannot be more than 100,000."
    return number, None


def check_material(form):
    errors = {}
    name = clean_text(form.get("name"))
    if not name:
        errors["name"] = "Enter the material name."
    elif len(name) > 120:
        errors["name"] = "Keep the name to 120 characters or fewer."
    category, unit = form.get("category", ""), form.get("unit", "")
    if category not in MATERIAL_CATEGORIES:
        errors["category"] = "Choose a category."
    if unit not in UNITS:
        errors["unit"] = "Choose a unit."
    spec, location = clean_text(form.get("specification")), clean_text(form.get("location"))
    if len(spec) > 150:
        errors["specification"] = "Keep the description to 150 characters or fewer."
    if len(location) > 100:
        errors["location"] = "Keep the location to 100 characters or fewer."
    quantity = minimum = None
    if unit in UNITS:
        quantity, problem = parse_quantity(form.get("quantity"), unit)
        if problem:
            errors["quantity"] = problem
        minimum, problem = parse_quantity(form.get("minimum"), unit)
        if problem:
            errors["minimum"] = problem
    return {"name": name, "category": category, "unit": unit, "specification": spec, "location": location,
            "quantity": quantity, "minimum": minimum}, errors
