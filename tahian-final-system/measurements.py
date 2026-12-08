"""Measurement records are never overwritten. Saving new numbers adds a NEW version and marks the older one as not current.
An order stores the measurement_id it was made with, so old orders keep their numbers."""
from db import execute, query_all, query_one
from rules import ALL_COLUMNS, CATEGORY_TITLES, fields_for

SAME_GARMENT_SQL = """customer_id = %s AND is_current AND lower(btrim(garment_type)) = lower(%s)
                      AND lower(coalesce(btrim(size_label), '')) = lower(%s)"""


def record_values(record):
    """[('Shoulder', Decimal('17.00')), ...] for the boxes that have a value."""
    return [(label, record[column]) for column, label in fields_for(record["measurement_category"])
            if record[column] is not None]


def load_measurement(measurement_id):
    if measurement_id is None:
        return None
    record = query_one("SELECT * FROM measurement_records WHERE measurement_id = %s", (measurement_id,))
    record["numbers"] = record_values(record)
    record["category_title"] = CATEGORY_TITLES[record["measurement_category"]]
    return record


def find_current(customer_id, garment, size_label):
    return query_one("SELECT * FROM measurement_records WHERE " + SAME_GARMENT_SQL, (customer_id, garment, size_label or ""))


def same_values(record, values):
    return all(record[column] == values.get(column) for column, label in fields_for(record["measurement_category"]))


def save_new_version(customer_id, garment, category, values, size_label, notes):
    """Add a version and return its id (the caller commits). The customer row is locked first,
    so two people saving at the same moment cannot both create a 'current' record."""
    query_one("SELECT customer_id FROM customers WHERE customer_id = %s FOR UPDATE", (customer_id,))
    execute("UPDATE measurement_records SET is_current = false WHERE " + SAME_GARMENT_SQL, (customer_id, garment, size_label or ""))
    columns = [column for column in ALL_COLUMNS if column in values]
    row = query_one(
        "INSERT INTO measurement_records (customer_id, garment_type, measurement_category, size_label, notes, " + ", ".join(columns)
        + ") VALUES (%s, %s, %s, %s, %s" + ", %s" * len(columns) + ") RETURNING measurement_id",
        [customer_id, garment, category, size_label or None, notes or ""] + [values[column] for column in columns])
    return row["measurement_id"]


def history_for_customer(customer_id):
    """Every record, newest first, with the orders that used it and what changed since the previous version of the same garment.
    changes is None for the first record of a garment."""
    records = query_all(
        """SELECT m.*, array(SELECT o.order_id FROM orders o WHERE o.measurement_id = m.measurement_id ORDER BY o.order_id) AS order_ids
           FROM measurement_records m WHERE m.customer_id = %s ORDER BY m.measurement_id""", (customer_id,))
    previous = {}
    for record in records:
        record["numbers"] = record_values(record)
        record["category_title"] = CATEGORY_TITLES[record["measurement_category"]]
        key = (record["garment_type"].strip().lower(), (record["size_label"] or "").lower())
        older = previous.get(key)
        record["changes"] = None if older is None else [
            {"label": label, "old": older[column], "new": record[column]}
            for column, label in fields_for(record["measurement_category"])
            if record[column] is not None and older[column] != record[column]]
        previous[key] = record
    return sorted(records, key=lambda r: (r["recorded_date"], r["measurement_id"]), reverse=True)
