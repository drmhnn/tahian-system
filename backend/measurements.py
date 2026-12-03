"""Measurement records. A measurement is never overwritten: saving new numbers adds a NEW
version and marks the older one as not current. Orders point at the exact version that
was used, so an old order never changes when the customer's measurements are updated."""
from db import execute, query_all, query_one
from rules import CATEGORY_TITLES, fields_for

ALL_COLUMNS = ["shoulder", "chest", "length", "sleeve", "waist", "hips", "pants_length", "inseam"]


def record_values(record):
    """[('Shoulder', Decimal('17.00')), ...] for the boxes that have a value."""
    return [(label, record[column]) for column, label in fields_for(record["measurement_category"])
            if record[column] is not None]


def same_values(record, values):
    """True when typed values are exactly what a saved record holds."""
    for column, label in fields_for(record["measurement_category"]):
        if record[column] != values.get(column):
            return False
    return True


def save_new_version(customer_id, garment, category, values, size_label, notes):
    """Add a measurement version and return its measurement_id. Does NOT commit.
    The customer row is locked first so two people saving at once cannot both become 'current'."""
    query_one("SELECT customer_id FROM customers WHERE customer_id = %s FOR UPDATE", (customer_id,))
    execute(
        """UPDATE measurement_records SET is_current = false
           WHERE customer_id = %s AND is_current AND lower(btrim(garment_type)) = lower(%s)
             AND lower(coalesce(btrim(size_label), '')) = lower(%s)""",
        (customer_id, garment, size_label or ""),
    )
    columns = [column for column in ALL_COLUMNS if column in values]
    sql = ("INSERT INTO measurement_records (customer_id, garment_type, measurement_category, size_label, notes, "
           + ", ".join(columns) + ") VALUES (%s, %s, %s, %s, %s, " + ", ".join(["%s"] * len(columns)) + ") RETURNING measurement_id")
    row = query_one(sql, [customer_id, garment, category, size_label or None, notes or ""] + [values[c] for c in columns])
    return row["measurement_id"]


def history_for_customer(customer_id):
    """Every record, newest first. Each gets .values, .order_ids (orders that used it) and
    .changes (what differs from the previous version of the same garment and size)."""
    records = query_all(
        """SELECT m.*, coalesce((SELECT array_to_string(array_agg(o.order_id ORDER BY o.order_id), ',')
                                 FROM orders o WHERE o.measurement_id = m.measurement_id), '') AS order_ids
           FROM measurement_records m WHERE m.customer_id = %s
           ORDER BY m.recorded_date DESC, m.measurement_id DESC""",
        (customer_id,),
    )
    for record in records:
        record["numbers"] = record_values(record)
        record["order_ids"] = [int(x) for x in record["order_ids"].split(",") if x]
        record["category_title"] = CATEGORY_TITLES[record["measurement_category"]]
        record["changes"] = None  # None = first record for this garment
        key = (record["garment_type"].lower().strip(), (record["size_label"] or "").lower())
        older = [r for r in records if r["measurement_id"] < record["measurement_id"]
                 and (r["garment_type"].lower().strip(), (r["size_label"] or "").lower()) == key]
        if older:
            previous = max(older, key=lambda r: r["measurement_id"])
            record["changes"] = [
                {"label": label, "old": previous[column], "new": record[column]}
                for column, label in fields_for(record["measurement_category"])
                if record[column] is not None and previous[column] != record[column]
            ]
    return records


def find_current(customer_id, garment, size_label):
    """The current saved record for this customer, garment and size (or None)."""
    return query_one(
        """SELECT * FROM measurement_records
           WHERE customer_id = %s AND is_current AND lower(btrim(garment_type)) = lower(%s)
             AND lower(coalesce(btrim(size_label), '')) = lower(%s)""",
        (customer_id, garment, size_label or ""),
    )
