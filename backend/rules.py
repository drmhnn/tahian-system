"""Business rules and input checks, all in one file.

Every check_* function receives the submitted form and returns two things:
  clean  - the cleaned values, ready to save
  errors - a dictionary {field name: message}. Empty means everything is valid.
The pages call these functions, so the same rule is never written twice."""
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

MAX_MONEY = Decimal("9999999.99")


# ------------------------------------------------------------ small helpers

def clean_text(value):
    """Trim the text and squeeze repeated spaces: '  Ana   Cruz ' -> 'Ana Cruz'."""
    return " ".join((value or "").split())


def parse_decimal(text, places=2):
    """Turn typed text into a Decimal (exact decimal number, never a float).
    Returns None when the text is not a plain number."""
    text = (text or "").strip().replace(",", "")
    if not re.fullmatch(r"\d+(\.\d+)?", text):
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    if -number.as_tuple().exponent > places:  # too many decimal places, e.g. 12.345
        return None
    return number.quantize(Decimal(1).scaleb(-places))


def parse_money(text):
    """Money: more than zero, at most MAX_MONEY, two decimals. None when invalid."""
    amount = parse_decimal(text, 2)
    if amount is None or amount <= 0 or amount > MAX_MONEY:
        return None
    return amount


# ------------------------------------------------------------ customers

CUSTOMER_TYPES = ("Individual", "Bulk")


def check_customer(form):
    """Name, mobile number (11 digits starting with 09) and type."""
    errors = {}
    name = clean_text(form.get("name"))
    mobile = re.sub(r"[\s\-()]", "", form.get("mobile", ""))  # spaces and dashes are fine
    customer_type = form.get("customer_type", "Individual")

    if not name:
        errors["name"] = "Enter the customer's name."
    elif len(name) > 80:
        errors["name"] = "Keep the name to 80 characters or fewer."
    if not re.fullmatch(r"09\d{9}", mobile):
        errors["mobile"] = "Enter 11 digits starting with 09, for example 0917 123 4567."
    if customer_type not in CUSTOMER_TYPES:
        errors["customer_type"] = "Choose Individual or Bulk."

    return {"name": name, "mobile": mobile, "customer_type": customer_type}, errors


def format_mobile(mobile):
    """09171234567 -> 0917 123 4567"""
    if mobile and len(mobile) == 11:
        return mobile[:4] + " " + mobile[4:7] + " " + mobile[7:]
    return mobile or ""


# ------------------------------------------------------------ garments and measurements

# Each field is (database column, label shown on screen). Numbers are in inches.
UPPER_FIELDS = [("shoulder", "Shoulder"), ("chest", "Chest"), ("length", "Length"), ("sleeve", "Sleeve")]
LOWER_FIELDS = [("waist", "Waist"), ("hips", "Hip"), ("pants_length", "Length"), ("inseam", "Inseam")]

# Which measurement template each ready-made garment uses.
GARMENTS = {
    "School Uniform": "upper",
    "Barong": "upper",
    "Polo": "upper",
    "Pants": "lower",
    "Dress": "upper",
}
CUSTOM_GARMENT = "Other / Custom"

CATEGORY_TITLES = {"upper": "Upper body", "lower": "Lower body", "both": "Upper and lower body"}


def fields_for(category):
    """The measurement fields of a category: 'upper', 'lower' or 'both'."""
    if category == "upper":
        return UPPER_FIELDS
    if category == "lower":
        return LOWER_FIELDS
    # Both sets on one garment: two different "Length" boxes need different names.
    return [(c, "Top length" if c == "length" else l) for c, l in UPPER_FIELDS] + \
           [(c, "Pants length" if c == "pants_length" else l) for c, l in LOWER_FIELDS]


def check_garment(form):
    """Garment name and measurement category. 'Other / Custom' needs a typed name and a template."""
    errors = {}
    garment = form.get("garment_type", "")
    if garment == CUSTOM_GARMENT:
        garment = clean_text(form.get("custom_garment"))
        category = form.get("custom_category", "")
        if not garment:
            errors["custom_garment"] = "Type the garment name."
        elif len(garment) > 100:
            errors["custom_garment"] = "Keep the garment name to 100 characters or fewer."
        if category not in CATEGORY_TITLES:
            errors["custom_category"] = "Choose which measurements this garment needs."
    elif garment in GARMENTS:
        category = GARMENTS[garment]
    else:
        errors["garment_type"] = "Choose a garment type."
        category = "upper"
    return garment, category, errors


def check_measurements(form, category, required):
    """Read the measurement boxes (named m_shoulder, m_chest ...).
    required=False (Bulk customers): leave them all empty, or fill in every box."""
    fields = fields_for(category)
    values, errors = {}, {}
    typed = [column for column, label in fields if form.get("m_" + column, "").strip()]

    if not typed and not required:
        return {}, {}
    for column, label in fields:
        text = form.get("m_" + column, "").strip()
        if not text:
            errors["m_" + column] = "Enter the " + label.lower() + "."
            continue
        number = parse_decimal(text, 2)
        if number is None or number <= 0 or number > 100:
            errors["m_" + column] = label + " must be a number from 0.01 to 100."
        else:
            values[column] = number
    return values, errors


# ------------------------------------------------------------ orders and payments

MAX_QUANTITY = 10000
MAX_DUE_DAYS = 366

PAYMENT_METHODS = ("Cash", "GCash")


def check_order(form, today):
    """Quantity, price, due date, notes, tailor choice and the Rush box."""
    errors = {}

    quantity_text = form.get("quantity", "").strip()
    if not re.fullmatch(r"\d+", quantity_text) or not 1 <= int(quantity_text) <= MAX_QUANTITY:
        errors["quantity"] = "Quantity must be a whole number from 1 to %d." % MAX_QUANTITY
        quantity = 1
    else:
        quantity = int(quantity_text)

    total = parse_money(form.get("total_price"))
    if total is None:
        errors["total_price"] = "Enter the total price (more than zero)."

    due_text = form.get("due_date", "").strip()
    due_date = None
    try:
        due_date = date.fromisoformat(due_text)
    except ValueError:
        errors["due_date"] = "Choose the promised pickup date."
    if due_date is not None:
        if due_date < today:
            errors["due_date"] = "The pickup date cannot be earlier than today (the order date)."
        elif due_date > today + timedelta(days=MAX_DUE_DAYS):
            errors["due_date"] = "Choose a pickup date within one year."

    notes = (form.get("design_notes") or "").strip()
    if len(notes) > 500:
        errors["design_notes"] = "Keep the notes to 500 characters or fewer."

    # A blank tailor choice means "Leave unassigned". Otherwise it is a tailor ID.
    tailor_text = form.get("tailor_id", "").strip()
    tailor_id = None
    if tailor_text:
        if re.fullmatch(r"\d+", tailor_text):
            tailor_id = int(tailor_text)
        else:
            errors["tailor_id"] = "Choose a tailor or Leave unassigned."

    clean = {
        "quantity": quantity, "total_price": total, "due_date": due_date,
        "design_notes": notes, "tailor_id": tailor_id,
        "is_rush": form.get("is_rush") == "on",
    }
    return clean, errors


def check_down_payment(form, total):
    """The optional down payment on the Create Order form."""
    text = form.get("down_payment", "").strip()
    method = form.get("payment_method", "Cash")
    if not text:
        return None, method, {}
    errors = {}
    amount = parse_money(text)
    if amount is None:
        errors["down_payment"] = "Enter an amount more than zero, or leave it empty."
    elif total is not None and amount > total:
        errors["down_payment"] = "The down payment cannot be more than the total price."
    if method not in PAYMENT_METHODS:
        errors["payment_method"] = "Choose Cash or GCash."
    return amount, method, errors


def payment_kind(amount, balance_before, payments_so_far):
    """Which kind of payment is this?
    - it settles the whole balance          -> 'full'
    - it is the first payment of the order  -> 'down_payment'
    - any later payment that leaves a rest  -> 'partial'"""
    if amount == balance_before:
        return "full"
    if payments_so_far == 0:
        return "down_payment"
    return "partial"


def like_pattern(text):
    """'%text%' for a LIKE search, where a typed % or _ means itself (not 'anything')."""
    escaped = text.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return "%" + escaped + "%"


# ------------------------------------------------------------ tailors

def check_tailor(form):
    """Name (2 to 60 characters), optional contact number and optional linked login account."""
    errors = {}
    name = clean_text(form.get("name"))
    if len(name) < 2:
        errors["name"] = "Full name must be at least 2 characters."
    elif len(name) > 60:
        errors["name"] = "Full name must be 60 characters or fewer."

    contact = re.sub(r"[\s\-()]", "", form.get("contact", ""))
    if contact and not re.fullmatch(r"09\d{9}", contact):
        errors["contact"] = "Enter an 11-digit mobile number starting with 09, e.g. 09171234567."

    user_text = form.get("user_id", "").strip()
    user_id = None
    if user_text:
        if re.fullmatch(r"\d{1,9}", user_text):
            user_id = int(user_text)
        else:
            errors["user_id"] = "Choose a login account from the list."
    return {"name": name, "contact": contact or None, "user_id": user_id}, errors


# ------------------------------------------------------------ inventory

MATERIAL_CATEGORIES = {"Fabric": "Fabrics", "Thread": "Threads", "Hardware": "Hardware / Notions"}
UNITS = {"m": "Meters", "pcs": "Pieces", "spools": "Spools"}
WHOLE_NUMBER_UNITS = ("pcs", "spools")          # countable things cannot be 2.5
# The reason must fit the direction of the adjustment (raising or lowering the quantity). Old stock log rows keep their old wording.
ADJUST_REASONS = {
    "increase": ("Restock / Purchase", "Returned material", "Stock correction", "Other"),
    "decrease": ("Material used", "Damaged material", "Missing material", "Stock correction", "Other"),
}
MAX_QUANTITY_STOCK = Decimal("100000")


def parse_quantity(text, unit):
    """A stock amount typed by a person. Returns (number, error_message).
    Meters may have up to 2 decimals; pieces and spools must be whole numbers."""
    text = (text or "").strip()
    if text == "":
        return None, "Enter a quantity. Use 0 if there is none."
    if unit in WHOLE_NUMBER_UNITS:
        if not re.fullmatch(r"\d{1,6}", text):
            return None, "Use a whole number for this unit."
        number = Decimal(text)
    else:
        number = parse_decimal(text, 2)
        if number is None or number < 0:
            return None, "Enter a number such as 12 or 12.5."
    if number > MAX_QUANTITY_STOCK:
        return None, "The quantity cannot be more than 100,000."
    return number, None


def check_material(form):
    """Add Material form: name, category, unit, starting quantity, minimum stock, specification, location."""
    errors = {}
    name = clean_text(form.get("name"))
    if not name:
        errors["name"] = "Enter the material name."
    elif len(name) > 120:
        errors["name"] = "Keep the name to 120 characters or fewer."
    category = form.get("category", "")
    if category not in MATERIAL_CATEGORIES:
        errors["category"] = "Choose a category."
    unit = form.get("unit", "")
    if unit not in UNITS:
        errors["unit"] = "Choose a unit."
    spec = clean_text(form.get("specification"))
    location = clean_text(form.get("location"))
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
    clean = {"name": name, "category": category, "unit": unit, "specification": spec, "location": location,
             "quantity": quantity, "minimum": minimum}
    return clean, errors
