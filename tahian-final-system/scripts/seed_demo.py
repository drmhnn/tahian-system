"""Fill tahian_demo_db with realistic but ENTIRELY FICTIONAL records for the recorded demonstration.

    python scripts/create_demo_accounts.py     (first: the accounts and the tailor roster)
    python scripts/seed_demo.py                 seed an empty demonstration database
    python scripts/seed_demo.py --check         only re-run the integrity checks on what is already there

It works on tahian_demo_db only (chosen by name, whatever DATABASE_URL says) and refuses to run when that database already has
business records. The same SEED always produces the same people, garments, prices and measurements.
Dates are relative to "today" (the real Asia/Manila date unless you pass --today), so seed again on the day you record
(python scripts/init_database.py demo --recreate) to get a fresh "due today", "overdue" and "New" picture.

What it never does: invent material deduction rules (stock changes are only initial, restock and adjust entries), send any SMS
(every pickup message is recorded as "simulated"), or use a real phone number (all numbers start with 0900)."""
import argparse
import sys
import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from random import Random
from zoneinfo import ZoneInfo

import psycopg

from dbtools import DEMO_DB, connect, describe, url_for_database
from demo_people import DEMO_ACCOUNTS, INACTIVE_TAILOR
from rules import GARMENTS

TZ = ZoneInfo("Asia/Manila")
SEED = 181
SHOP = "Morsons HOME Industries"

INDIVIDUALS = [
    "Maricel Dela Cruz", "Jonathan Villanueva", "Rosalinda Aquino", "Ricardo Mendoza", "Anna Liza Bautista", "Gerardo Santos",
    "Cecilia Navarro", "Emmanuel Torres", "Jocelyn Garcia", "Roberto Castillo", "Lourdes Fernandez", "Armando Pascual",
    "Teresita Domingo", "Reynaldo Soriano", "Marilou Ramirez", "Alberto Salazar", "Norma Tolentino", "Dennis Magsaysay",
    "Corazon Lim", "Eduardo Tan", "Grace Ann Uy", "Mark Anthony Flores", "Kristine Joy Manalo", "John Paul Evangelista",
    "Cherry Mae Rivera", "Renato Cruz", "Imelda Valdez", "Fernando Gonzales", "Beverly Ong", "Joselito Panganiban",
    "Maribel Hernandez", "Rodolfo Agustin", "Elizabeth Ocampo", "Nestor Lazaro", "Jennifer Macaraeg", "Arnel Bondoc",
    "Princess Mae Dacanay", "Vicente Ignacio", "Leonora Cabanilla", "Christian Jay Pineda"]
# (name, garments it usually orders). Schools, offices and groups: Bulk customers.
BULK = [
    ("Sampaguita Integrated School", ["School Uniform", "PE Uniform", "Pants"]), ("Mabini Community High School", ["School Uniform", "PE Uniform"]),
    ("Dalisay Learning Center", ["School Uniform", "Polo"]), ("Kalikasan Rural Health Unit", ["Scrub Suit", "Polo"]),
    ("Bayanihan Credit Cooperative", ["Polo", "Pants"]), ("Pioneer Security Services", ["Security Guard Uniform", "Pants"]),
    ("San Isidro Parish Choir", ["Choir Robe"]), ("Bagong Silang Barangay Hall", ["Polo", "Pants"]),
    ("Harana Catering Services", ["Chef Uniform"]), ("Tala Medical Clinic", ["Scrub Suit"])]
CUSTOM_CATEGORY = {"Filipiniana Terno": "both", "Chef Uniform": "both", "Scrub Suit": "both", "Security Guard Uniform": "both", "PE Uniform": "both",
                   "Choir Robe": "upper", "Graduation Toga": "upper", "Altar Server Cassock": "upper", "Maxi Skirt": "lower"}
CATEGORY = {**GARMENTS, **CUSTOM_CATEGORY}
INDIVIDUAL_POOL = ["Barong"] * 4 + ["Polo"] * 3 + ["Pants"] * 3 + ["School Uniform"] * 3 + ["Dress"] * 3 + ["Filipiniana Terno", "Graduation Toga", "Altar Server Cassock", "Maxi Skirt"]
PRICE = {"School Uniform": 1350, "Barong": 3200, "Polo": 520, "Pants": 780, "Dress": 2400, "Filipiniana Terno": 4800, "Chef Uniform": 1450,
         "Scrub Suit": 1100, "Security Guard Uniform": 1500, "PE Uniform": 650, "Choir Robe": 1250, "Graduation Toga": 1800,
         "Maxi Skirt": 900, "Altar Server Cassock": 1600}
NOTES = {"Barong": ["Wedding sponsor, slim fit", "Embroidered front, long sleeves", "For a christening, add name tag inside"],
         "Dress": ["Knee length, zipper at the back", "Add 1 inch to the hem allowance"], "Pants": ["Straight cut, two back pockets", "Hem after fitting"],
         "Polo": ["Embroider the logo on the left chest", "Short sleeves, slightly loose"], "School Uniform": ["Add name label, allow room for growth", "Pleated skirt, white blouse"],
         "Filipiniana Terno": ["Butterfly sleeves, for a town fiesta"], "Scrub Suit": ["Two chest pockets, drawstring waist"],
         "Chef Uniform": ["Double-breasted jacket, black pants"], "Security Guard Uniform": ["Epaulettes and name patch"],
         "PE Uniform": ["Shirt and jogging pants, school colors"], "Choir Robe": ["Satin trim at the collar"]}
SIZES = {"Small": 34, "Medium": 38, "Large": 42, "XL": 46}
SLEEVE = {"Barong": 24, "Polo": 9, "School Uniform": 9, "Dress": 8, "Filipiniana Terno": 12, "Chef Uniform": 24, "Scrub Suit": 9,
          "Security Guard Uniform": 10, "PE Uniform": 9, "Choir Robe": 24, "Graduation Toga": 24, "Altar Server Cassock": 24}
LENGTH = {"Barong": 30, "Polo": 28, "School Uniform": 26, "Dress": 40, "Filipiniana Terno": 44, "Choir Robe": 52, "Altar Server Cassock": 54, "Graduation Toga": 50}
FIELDS = {"upper": ["shoulder", "chest", "length", "sleeve"], "lower": ["waist", "hips", "pants_length", "inseam"]}
FIELDS["both"] = FIELDS["upper"] + FIELDS["lower"]

# Days before "today" on which each Claimed order was picked up, how long each Ready order has waited and its due-date offset,
# and the due-date offsets of the In Progress orders (negative = overdue, 0 = due today).
CLAIM_DAYS = [0, 0, 0, 1, 1, 1, 2, 3, 3, 4, 5, 5, 6, 7, 8, 9, 9, 10, 11, 12, 13, 14, 15, 16, 17, 19, 20, 21, 22, 23, 25, 26, 27, 28, 29,
              30, 32, 33, 35, 37, 38, 40, 42, 44, 46, 48, 51, 54, 58, 63, 69, 76]
RUSH_CLAIMS, RECLAIM = {2, 9, 15, 24, 33, 40}, 26
READY = [(0, 0), (0, 1), (0, 3), (1, -1), (1, 0), (2, -2), (2, 2), (3, 1), (4, 4), (5, 2), (6, 5), (7, -1), (9, 3), (12, -4)]
RUSH_READY, BACK_READY = {3, 8}, {8, 12}
OVERDUE_AND_TODAY = [-7, -5, -3, -2, -1, -1, 0, 0, 0, 0]
UPCOMING = [1, 1, 2, 2, 3, 3, 4, 5, 5, 6, 7, 7, 8, 9, 10, 10, 11, 12, 14, 15, 17, 18, 20, 21]
RUSH_IN_PROGRESS = {2, 8} | {10 + i for i in (7, 12, 16, 19)}
RECENT = {10 + i: hours for i, hours in zip((4, 7, 9, 11, 14, 18, 21), (1.5, 3, 5, 9, 14, 19, 22))}      # created in the last day
OLD_UNASSIGNED = {10 + 2: 6, 10 + 13: 4, 10 + 20: 9}                                                      # slot -> days waiting
UNASSIGNED = set(RECENT) - {10 + 18, 10 + 21} | set(OLD_UNASSIGNED)
PAY_PLAN = {10 + 4: "unpaid", 10 + 7: "unpaid", 10 + 9: "unpaid", 10 + 11: "down", 10 + 14: "unpaid", 10 + 18: "down", 10 + 21: "down",
            10 + 2: "down", 10 + 13: "unpaid", 10 + 20: "unpaid"}
BACK_TO_PROGRESS = 1       # an In Progress order that was Ready, then sent back for a fitting fix

ITEMS = [  # name, specification, category, location, unit, quantity now, minimum
    ("Polycotton Fabric", "White", "Fabric", "Rack A-1", "m", 85.5, 20), ("Polycotton Fabric", "Navy blue", "Fabric", "Rack A-2", "m", 62, 20),
    ("Gabardine", "Black", "Fabric", "Rack A-3", "m", 18.5, 25), ("Gabardine", "Khaki", "Fabric", "Rack A-4", "m", 0, 20),
    ("Cotton Poplin", "Sky blue", "Fabric", "Rack A-5", "m", 44, 15), ("Jusi Barong Cloth", "Ivory", "Fabric", "Rack B-1", "m", 28, 10),
    ("Pina-Silk Blend", "Cream", "Fabric", "Rack B-2", "m", 9.5, 10), ("Katrina Fabric", "Maroon", "Fabric", "Rack B-3", "m", 52, 15),
    ("Drill Cloth", "Olive green", "Fabric", "Rack B-4", "m", 36, 12), ("Satin Lining", "White", "Fabric", "Rack B-5", "m", 31, 10),
    ("Scrub Fabric", "Teal green", "Fabric", "Rack A-6", "m", 41, 15), ("Polyester Thread", "Black", "Thread", "Shelf C-1", "spools", 24, 10),
    ("Polyester Thread", "White", "Thread", "Shelf C-1", "spools", 3, 10), ("Polyester Thread", "Navy blue", "Thread", "Shelf C-2", "spools", 17, 8),
    ("Polyester Thread", "Maroon", "Thread", "Shelf C-2", "spools", 0, 6), ("Shirt Buttons", "4-hole 11 mm white", "Hardware", "Bin D-1", "pcs", 600, 200),
    ("Shirt Buttons", "4-hole 11 mm black", "Hardware", "Bin D-1", "pcs", 120, 200), ("Barong Buttons", "Mother-of-pearl style", "Hardware", "Bin D-2", "pcs", 150, 60),
    ("Zipper", "7 inch black", "Hardware", "Bin D-3", "pcs", 85, 30), ("Zipper", "22 inch navy blue", "Hardware", "Bin D-3", "pcs", 0, 20),
    ("Elastic Band", "1 inch", "Hardware", "Bin D-4", "m", 40, 15), ("Fusible Interfacing", "White", "Hardware", "Rack B-6", "m", 23, 8),
    ("Hook and Eye Set", "Standard", "Hardware", "Bin D-5", "pcs", 240, 100), ("Sewing Needles", "Universal", "Hardware", "Bin D-6", "pcs", 45, 50),
    ("Velcro Tape", "2 inch", "Hardware", "Bin D-7", "m", 14.5, 5)]


def money(value):
    return Decimal(value).quantize(Decimal("0.01"))


def build(today, now):
    """The whole dataset as plain Python lists (nothing touches the database here). `today` is a date, `now` an aware datetime."""
    rng = Random(SEED)
    day = lambda n: today - timedelta(days=n)           # n days ago

    def at(on, lo, hi):
        """A time between hours lo and hi on that day. Nothing is placed in the future: today's times stop before `now`."""
        when = datetime.combine(on, time(rng.randint(lo, hi - 1), rng.randint(0, 59)), TZ)
        return min(when, now - timedelta(minutes=rng.randint(5, 60))) if on >= today else when
    staff = ["demo_staff1", "demo_staff2"]
    tailors = [u for u, _, role in DEMO_ACCOUNTS if role == "tailor"]

    # ---- 1. The 100 orders as "slots": stage, dates, rush, payment plan. Customers, garments and prices come next. ----
    slots = []
    for i, ago in enumerate(CLAIM_DAYS):
        rush = i in RUSH_CLAIMS
        gap = 2 if i == RECLAIM else rng.choice([1, 1, 2]) if rush else rng.choice([1, 1, 2, 2, 3, 4])
        ready, work = day(ago + gap), rng.randint(1, 3) if rush else rng.randint(3, 12)
        started = ready - timedelta(days=work)
        due = started + timedelta(days=rng.randint(2, 4)) if rush else max(started, ready + timedelta(days=rng.choice([-2, -1, 0, 0, 1, 2, 3, 5])))
        slots.append(dict(stage="claimed", rush=rush, order_date=started, due=due, ready=ready, claimed=day(ago), former=ago >= 58,
                          rework="reclaim" if i == RECLAIM else None, plan=rng.choice(["full_one"] * 7 + ["down_full"] * 9 + ["down_partial_full"] * 4)))
    for i, (ago, offset) in enumerate(READY):
        rush = i in RUSH_READY
        ready, work = day(ago), rng.randint(1, 3) if rush else rng.randint(3, 10)
        work = max(work, 4) if i in BACK_READY else work                # room for Ready, sent back, Ready again
        slots.append(dict(stage="ready", rush=rush, order_date=ready - timedelta(days=work), due=today + timedelta(days=offset), ready=ready,
                          rework="ready_back" if i in BACK_READY else None,
                          plan=["full_before", "full_before", "balance", "balance", "balance_partial"][i % 5] if i < 10 else ["full_before", "balance"][i % 2]))
    plans = ["down"] * 11 + ["down_partial"] * 5 + ["full_one"] * 4 + ["down_full"] * 4
    rng.shuffle(plans)
    for i, offset in enumerate(OVERDUE_AND_TODAY + UPCOMING):
        rush = i in RUSH_IN_PROGRESS
        started = day(rng.randint(1, 3) if rush else rng.randint(1, 14)) if offset >= 0 else today + timedelta(days=offset - rng.randint(4, 8))
        slot = dict(stage="in_progress", rush=rush, order_date=started, due=today + timedelta(days=offset), rework=None,
                    plan=PAY_PLAN.get(i) or plans.pop())
        if i in RECENT:
            slot["created"] = now - timedelta(hours=RECENT[i])
            slot["order_date"] = slot["created"].astimezone(TZ).date()
        if i in OLD_UNASSIGNED:
            slot["order_date"] = day(OLD_UNASSIGNED[i])
        if i == BACK_TO_PROGRESS:                      # was Ready on day 6, sent back on day 5 (fitting problem), due day 5
            slot.update(order_date=day(12), due=day(5), ready=day(6), rework="in_progress_back", plan="down")
        slot["unassigned"] = i in UNASSIGNED
        slots.append(slot)
    for number, slot in enumerate(slots):
        slot["created"] = slot.get("created") or at(slot["order_date"], 8, 17)
        slot["number"] = number
    slots.sort(key=lambda s: (s["created"], s["number"]))

    # ---- 2. Customers: who orders how often ----
    people = [(name, "Individual", None) for name in INDIVIDUALS] + [(name, "Bulk", garments) for name, garments in BULK]
    order_counts = {}
    shuffled = INDIVIDUALS[:]
    rng.shuffle(shuffled)
    for name, count in zip(shuffled, [6, 5, 5, 5, 4, 4] + [2] * 15 + [1] * 15 + [0] * 4):
        order_counts[name] = count
    for (name, garments), count in zip(BULK, [5, 4, 4, 3, 3, 2, 2, 1, 1, 1]):
        order_counts[name] = count
    pool = [name for name, count in order_counts.items() for _ in range(count)]
    rng.shuffle(pool)
    assert len(pool) == len(slots) == 100, (len(pool), len(slots))
    numbers = set()

    def mobile():
        while True:
            value = "0900" + str(rng.randint(1000000, 9999999))
            if value not in numbers:
                numbers.add(value)
                return value

    customers = {}
    for name, kind, garments in people:
        favourites = garments or [rng.choice(INDIVIDUAL_POOL) for _ in range(3 if order_counts[name] >= 4 else 2 if order_counts[name] == 2 else 1)]
        customers[name] = dict(name=name, type=kind, mobile=mobile(), favourites=favourites, orders=[], chest=rng.randint(32, 46) + rng.choice([0, 0.5]))
    customers["Princess Mae Dacanay"]["mobile"] = customers["Vicente Ignacio"]["mobile"]       # one family number shared by two customers

    # ---- 3. Garments, measurements (versions), prices, tailors, history, payments ----
    measurements, mkey, current = [], 0, {}

    def measure(customer, garment, size, on):
        """The measurement record an order on date `on` uses: the current one, or a new version when the numbers changed."""
        nonlocal mkey
        category, chest = CATEGORY[garment], SIZES[size] if size else customer["chest"]
        key = (customer["name"], garment, size)
        if key in current and rng.random() < 0.65:
            return current[key]["key"]
        base = {"shoulder": 14 + (chest - 32) * 0.32, "chest": chest, "length": LENGTH.get(garment, 28) + rng.choice([-1, 0, 0, 1]), "sleeve": SLEEVE.get(garment, 9),
                "waist": chest - rng.randint(3, 9), "hips": chest + rng.randint(-1, 5), "pants_length": 40 + rng.choice([-2, 0, 0, 2]), "inseam": 29 + rng.choice([-1, 0, 1])}
        values = {f: money(round(base[f] * 2) / 2) for f in FIELDS[category]}
        if key in current:                                                 # a changed body: nudge a few numbers
            old = current[key]["values"]
            values = dict(old)
            for field in rng.sample(sorted(old), 2):
                values[field] = money(max(Decimal("1"), old[field] + Decimal(str(rng.choice([-1, -0.5, 0.5, 1, 1.5])))))
            current[key]["is_current"] = False
        mkey += 1
        record = dict(key=mkey, customer=customer["name"], garment=garment, category=category, size=size, recorded=on, values=values, is_current=True,
                      notes="Measured again, body changed" if key in current else "")
        measurements.append(record)
        current[key] = record
        return mkey

    tailor_cycle = {"Barong": [0, 3], "Filipiniana Terno": [0, 3], "Dress": [3, 0, 1], "Pants": [1, 2, 4], "Polo": [1, 2, 4], "Maxi Skirt": [3, 1]}
    orders = []
    for slot, name in zip(slots, pool):
        customer = customers[name]
        bulk = customer["type"] == "Bulk"
        garment = rng.choice(customer["favourites"])
        size = rng.choice(list(SIZES)) if bulk and rng.random() < 0.8 else None
        quantity = rng.randint(10, 36) if bulk else rng.choice([1, 1, 1, 1, 2])
        unit = PRICE[garment] * (0.8 if bulk else 1) * rng.choice([0.9, 1, 1, 1, 1.1, 1.25])
        total = money(round(unit * quantity / 50) * 50)
        order = dict(slot, customer=name, garment=garment, quantity=quantity, total=total, size=size, notes=rng.choice(NOTES.get(garment, ["Standard tailoring"])),
                     measurement=None if bulk and size is None else measure(customer, garment, size if bulk else None, slot["order_date"]))
        customer["orders"].append(order)
        # who works on it
        if slot["stage"] == "in_progress" and slot["unassigned"]:
            order["tailor"] = None
        elif slot.get("former"):
            order["tailor"] = INACTIVE_TAILOR
        else:
            order["tailor"] = tailors[rng.choice(tailor_cycle.get(garment, range(5)))]
        order["creator"] = rng.choice(staff * 3 + ["demo_owner"])
        orders.append(order)

    for order in orders:
        order["events"] = history(order, rng, at)
        order["first_ready"] = next((e[2].astimezone(TZ).date() for e in order["events"] if e[1] == "ready"), None)
        if order["stage"] == "claimed":
            order["claimed"] = order["events"][-1][2].astimezone(TZ).date()
        order["payments"] = payments(order, rng, staff, today)
        # The balance printed in the pickup text: what was still unpaid on the day the order first became Ready.
        order["ready_balance"] = (order["total"] - sum(p["amount"] for p in order["payments"] if p["date"] < order["first_ready"])) if order["first_ready"] else None

    for name, customer in customers.items():
        mine = customer["orders"]
        first = min((o["created"] for o in mine), default=None)
        if first:
            customer["created"] = first - timedelta(minutes=rng.randint(3, 45)) - (timedelta(days=rng.randint(1, 5)) if rng.random() < 0.25 else timedelta())
        else:
            customer["created"] = now - timedelta(hours=[3, 30, 60, 110][INDIVIDUALS.index(name) % 4] if name in INDIVIDUALS else 5)
    waiting = [c for c in customers.values() if not c["orders"]]
    for customer, garment in zip(waiting[:2], ["Barong", "Dress"]):           # measured at the counter, no order yet
        measure(customer, garment, None, customer["created"].astimezone(TZ).date())

    return dict(customers=sorted(customers.values(), key=lambda c: c["created"]), measurements=measurements, orders=orders,
                tailors=tailors, items=stock(rng, today, now, staff), today=today, now=now)


def history(order, rng, at):
    """The stage log: (previous, new, time, username, request id). The first entry is the order being created."""
    accounts = {username for username, _, _ in DEMO_ACCOUNTS}
    staff = lambda: rng.choice(["demo_staff1", "demo_staff2"])
    worker = lambda: order["tailor"] if order["tailor"] in accounts and rng.random() < 0.7 else staff()      # a tailor, usually, marks it Ready

    def request(user):          # tailors who used the phone (QR or My Work) leave a request id, as the real app does
        return str(uuid.uuid5(uuid.NAMESPACE_URL, "tahian-demo/%d/%d" % (order["number"], len(events)))) if user in accounts and user.startswith("demo_tailor") and rng.random() < 0.5 else None

    events = [(None, "in_progress", order["created"], order["creator"], None)]
    if order["stage"] == "in_progress" and order["rework"] is None:
        return events
    ready_at = lambda on: at(on, 9, 15)
    if order["rework"] == "ready_back":                  # Ready, sent back for an adjustment, Ready again
        user, first = worker(), ready_at(order["ready"] - timedelta(days=2))
        events += [("in_progress", "ready", first, user, request(user)), ("ready", "in_progress", first + timedelta(days=1, minutes=rng.randint(10, 90)), staff(), None)]
        user = worker()
        events.append(("in_progress", "ready", ready_at(order["ready"]), user, request(user)))
    else:
        user = worker()
        events.append(("in_progress", "ready", ready_at(order["ready"]), user, request(user)))
    if order["rework"] == "in_progress_back":            # sent back after a fitting problem; still In Progress
        events.append(("ready", "in_progress", events[-1][2] + timedelta(days=1, minutes=rng.randint(10, 90)), "demo_staff1", None))
    if order["stage"] == "claimed":
        claimer = rng.choice(["demo_staff1", "demo_staff2", "demo_owner"])
        if order["rework"] == "reclaim":                 # claimed by mistake, put back by the Owner, claimed again the next day
            first = at(order["claimed"] - timedelta(days=1), 10, 17)
            events += [("ready", "claimed", first, claimer, None), ("claimed", "ready", first + timedelta(hours=2), "demo_owner", None),
                       ("ready", "claimed", at(order["claimed"], 10, 18), claimer, None)]
        else:
            events.append(("ready", "claimed", max(at(order["claimed"], 10, 18), events[-1][2] + timedelta(minutes=30)), claimer, None))
    for earlier, later in zip(events, events[1:]):
        assert later[2] > earlier[2], (order["number"], events)
    return events


def payments(order, rng, staff, today):
    """The payment rows. The kind follows the application's own rule: settles the balance = full, first = down payment, else partial.
    Payments before the first Ready event are dated before it, so the pickup text shows a balance that really was due."""
    total, plan, start = order["total"], order["plan"], order["order_date"]
    end = order["claimed"] if order["stage"] == "claimed" else today                       # the last day a payment can happen
    early = min(max(start, order["first_ready"] - timedelta(days=1) if order["first_ready"] else end), today)    # latest day "before Ready"
    mid = start + (early - start) // 2
    share = min(max(Decimal(50), money(round(total * Decimal(str(rng.choice([0.3, 0.4, 0.5, 0.5, 0.6]))) / 50) * 50)), total - 50)
    extra = money(max(50, round((total - share) / 3 / 50) * 50))
    steps = {"unpaid": [], "down": [(start, share)], "balance": [(start, share)], "full_before": [(rng.choice([start, early]), total)],
             "full_one": [(rng.choice([start, early, end]), total)], "balance_partial": [(start, share), (mid, extra)], "down_partial": [(start, share), (mid, extra)],
             "down_full": [(start, share), (end if order["stage"] != "in_progress" else min(today, start + timedelta(days=1)), total - share)],
             "down_partial_full": [(start, share), (mid, extra), (end, total - share - extra)]}[plan]
    rows, paid = [], Decimal(0)
    for when, amount in steps:
        assert amount > 0 and paid + amount <= total, (order["number"], plan)
        kind = "full" if paid + amount == total else "down_payment" if not rows else "partial"
        rows.append(dict(date=when, amount=amount, method=rng.choice(["Cash", "GCash", "Cash"] if amount < 5000 else ["Cash", "GCash"]), kind=kind, user=order["creator"] if not rows else rng.choice(staff + ["demo_owner"])))
        paid += amount
    return rows


def stock(rng, today, now, staff):
    """Inventory items with their log: opening stock, then restocks and adjustments, ending exactly at the quantity shown."""
    items = []
    for name, spec, category, location, unit, target, minimum in ITEMS:
        whole = unit != "m"
        target = Decimal(str(target))
        start = Decimal(rng.randint(60, 140) if whole else rng.randint(40, 90)) + (Decimal("0.5") if not whole and rng.random() < 0.3 else 0)
        if whole and target > 100:
            start = target + Decimal(rng.randint(50, 200))
        running, log = start, [("initial", start, "Opening stock when the material was added", 95)]
        for age in sorted(rng.sample(range(2, 80), rng.randint(3, 5)), reverse=True):
            if running < start * Decimal("0.35") or rng.random() < 0.3:
                amount = Decimal(rng.randint(20, 80) if whole else rng.randint(10, 40))
                running += amount
                log.append(("restock", amount, "Restocked: " + rng.choice(["supplier delivery", "bought at Divisoria", "weekly purchase"]), age))
            else:
                amount = min(running, Decimal(rng.randint(5, 30) if whole else rng.randint(3, 15)))
                if amount > 0:
                    running -= amount
                    log.append(("adjust", -amount, rng.choice(["Material used: alterations", "Material used: rush orders", "Damaged material: cutting mistake", "Stock correction: shelf count"]), age))
        delta = target - running
        if delta > 0:
            log.append(("restock", delta, "Restocked: " + rng.choice(["supplier delivery", "bought at Divisoria"]), rng.randint(0, 1)))
        elif delta < 0:
            log.append(("adjust", delta, rng.choice(["Material used: regular orders", "Stock correction: shelf count"]), rng.randint(0, 1)))
        entries = []
        for action, change, reason, age in sorted(log, key=lambda e: -e[3]):
            entries.append((action, change, reason, min(datetime.combine(today - timedelta(days=age), time(rng.randint(8, 17), rng.randint(0, 59)), TZ), now - timedelta(minutes=10)),
                            "demo_owner" if action == "initial" else rng.choice(staff)))
        items.append(dict(name=name, spec=spec, category=category, location=location, unit=unit, quantity=target, minimum=Decimal(str(minimum)), log=entries))
    return items


# ---------------------------------------------------------------------------------------------------------------------
def insert(connection, plan):
    """Write the plan into an EMPTY database in one transaction (all or nothing)."""
    users = {row[1]: row[0] for row in connection.execute("SELECT user_id, username FROM users")}
    missing = [u for u, _, _ in DEMO_ACCOUNTS if u not in users]
    if missing:
        sys.exit("The demonstration accounts are missing (%s). Run python scripts/create_demo_accounts.py first." % ", ".join(missing[:3]))
    tailor_ids = {}
    for number, username in enumerate(plan["tailors"], start=1):
        row = connection.execute("UPDATE tailors SET contact = %s WHERE user_id = %s RETURNING tailor_id", ("0900" + "%07d" % (1000 + number * 111), users[username])).fetchone()
        if row is None:
            sys.exit("%s has no tailor roster entry. Run create_demo_accounts.py again on a fresh database." % username)
        tailor_ids[username] = row[0]
    tailor_ids[INACTIVE_TAILOR] = connection.execute("INSERT INTO tailors (full_name, contact, is_active) VALUES (%s, %s, false) RETURNING tailor_id",
                                                     (INACTIVE_TAILOR, "09000001999")).fetchone()[0]

    customer_ids = {}
    for c in plan["customers"]:
        customer_ids[c["name"]] = connection.execute("INSERT INTO customers (full_name, mobile_number, customer_type, created_at) VALUES (%s, %s, %s, %s) RETURNING customer_id",
                                                     (c["name"], c["mobile"], c["type"], c["created"])).fetchone()[0]
    measurement_ids = {}
    for m in sorted(plan["measurements"], key=lambda m: (m["recorded"], m["key"])):
        columns = list(m["values"])
        measurement_ids[m["key"]] = connection.execute(
            "INSERT INTO measurement_records (customer_id, garment_type, measurement_category, size_label, recorded_date, is_current, notes, "
            + ", ".join(columns) + ") VALUES (%s, %s, %s, %s, %s, %s, %s" + ", %s" * len(columns) + ") RETURNING measurement_id",
            [customer_ids[m["customer"]], m["garment"], m["category"], m["size"], m["recorded"], m["is_current"], m["notes"]] + [m["values"][c] for c in columns]).fetchone()[0]

    for o in sorted(plan["orders"], key=lambda o: (o["created"], o["number"])):
        order_id = connection.execute(
            """INSERT INTO orders (customer_id, tailor_id, measurement_id, created_by, garment_type, quantity, design_notes, total_price, stage, is_rush,
                                   order_date, due_date, claimed_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING order_id""",
            (customer_ids[o["customer"]], tailor_ids.get(o["tailor"]), measurement_ids.get(o["measurement"]), users[o["creator"]], o["garment"], o["quantity"],
             o["notes"], o["total"], o["stage"], o["rush"], o["order_date"], o["due"], o["claimed"] if o["stage"] == "claimed" else None)).fetchone()[0]
        first_ready_log = None
        for previous, new, when, username, request_id in o["events"]:
            log_id = connection.execute("INSERT INTO order_stage_logs (order_id, user_id, previous_stage, new_stage, request_id, changed_at) VALUES (%s, %s, %s, %s, %s, %s) RETURNING log_id",
                                        (order_id, users[username], previous, new, request_id, when)).fetchone()[0]
            if new == "ready" and first_ready_log is None:
                first_ready_log = (log_id, when)
        for p in o["payments"]:
            connection.execute("INSERT INTO payments (order_id, recorded_by, amount, payment_method, payment_kind, payment_date) VALUES (%s, %s, %s, %s, %s, %s)",
                               (order_id, users[p["user"]], p["amount"], p["method"], p["kind"], p["date"]))
        if first_ready_log:               # the pickup text of the first Ready event, recorded as simulated (nothing is ever sent)
            customer = next(c for c in plan["customers"] if c["name"] == o["customer"])
            text = "%s: Hi %s, your order ORD %d is ready for pickup. " % (SHOP, o["customer"], order_id)
            text += "Balance due: PHP {:,.2f}.".format(o["ready_balance"]) if o["ready_balance"] > 0 else "It is fully paid."
            connection.execute("""INSERT INTO notification_logs (stage_log_id, attempt_number, status, recipient, message_text, attempted_at, updated_at)
                                  VALUES (%s, 1, 'simulated', %s, %s, %s, %s)""", (first_ready_log[0], customer["mobile"], text, first_ready_log[1], first_ready_log[1]))

    for item in plan["items"]:
        item_id = connection.execute("""INSERT INTO inventory_items (name, specification, category, location, current_qty, min_threshold, unit, last_updated)
                                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING item_id""",
                                     (item["name"], item["spec"], item["category"], item["location"], item["quantity"], item["minimum"], item["unit"], item["log"][-1][3])).fetchone()[0]
        for action, change, reason, when, username in item["log"]:
            connection.execute("INSERT INTO stock_logs (item_id, user_id, action_type, quantity_changed, reason, logged_at) VALUES (%s, %s, %s, %s, %s, %s)",
                               (item_id, users[username], action, change, reason, when))


def check(connection, today):
    """Integrity and coverage checks on what is in the database. Returns [(description, passed, detail)]."""
    one = lambda sql, *params: connection.execute(sql, params or None).fetchone()[0]       # no params: a literal % in LIKE is fine
    results = []

    def rule(text, sql, *params, expect=0):
        found = one(sql, *params)
        results.append((text, found == expect, "found %s" % found))

    def coverage(text, sql, minimum, *params):
        found = one(sql, *params)
        results.append((text, found >= minimum, "%s (needs at least %s)" % (found, minimum)))

    rule("Every order's current stage equals its last stage-log entry",
         "SELECT count(*) FROM orders o WHERE o.stage <> (SELECT new_stage FROM order_stage_logs l WHERE l.order_id = o.order_id ORDER BY log_id DESC LIMIT 1)")
    rule("Stage history is one unbroken chain of single steps",
         """SELECT count(*) FROM (SELECT order_id, previous_stage, new_stage, lag(new_stage) OVER (PARTITION BY order_id ORDER BY log_id) AS before,
                                  row_number() OVER (PARTITION BY order_id ORDER BY log_id) AS n FROM order_stage_logs) s
            WHERE (n = 1 AND previous_stage IS NOT NULL) OR (n > 1 AND previous_stage IS DISTINCT FROM before)
               OR abs(array_position(ARRAY['in_progress','ready','claimed'], new_stage) - coalesce(array_position(ARRAY['in_progress','ready','claimed'], previous_stage), 1)) > 1""")
    rule("Stage-log times increase and nothing is in the future",
         "SELECT count(*) FROM (SELECT changed_at, lag(changed_at) OVER (PARTITION BY order_id ORDER BY log_id) AS before FROM order_stage_logs) s WHERE changed_at <= before OR changed_at > now()")
    rule("Claimed date = the day of the last claim, and only claimed orders have one",
         """SELECT count(*) FROM orders o WHERE (o.stage = 'claimed') <> (o.claimed_date IS NOT NULL) OR (o.stage = 'claimed' AND o.claimed_date <>
            (SELECT (changed_at AT TIME ZONE 'Asia/Manila')::date FROM order_stage_logs l WHERE l.order_id = o.order_id AND l.new_stage = 'claimed' ORDER BY log_id DESC LIMIT 1))""")
    rule("The creation log is on the order date", "SELECT count(*) FROM orders o JOIN order_stage_logs l ON l.order_id = o.order_id AND l.previous_stage IS NULL WHERE (l.changed_at AT TIME ZONE 'Asia/Manila')::date <> o.order_date")
    rule("Nobody is paid more than the order total",
         "SELECT count(*) FROM orders o WHERE (SELECT coalesce(sum(amount), 0) FROM payments p WHERE p.order_id = o.order_id) > o.total_price")
    rule("Claimed orders are fully paid",
         "SELECT count(*) FROM orders o WHERE o.stage = 'claimed' AND o.total_price <> (SELECT coalesce(sum(amount), 0) FROM payments p WHERE p.order_id = o.order_id)")
    rule("Payment kinds follow the application rule (full settles, first = down payment, else partial)",
         """SELECT count(*) FROM (SELECT p.payment_kind, p.amount, o.total_price, row_number() OVER w AS n, coalesce(sum(p.amount) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS before
            FROM payments p JOIN orders o ON o.order_id = p.order_id WINDOW w AS (PARTITION BY p.order_id ORDER BY p.payment_id)) s
            WHERE payment_kind <> CASE WHEN before + amount = total_price THEN 'full' WHEN n = 1 THEN 'down_payment' ELSE 'partial' END""")
    rule("Payment dates are between the order date and today",
         "SELECT count(*) FROM payments p JOIN orders o ON o.order_id = p.order_id WHERE p.payment_date < o.order_date OR p.payment_date > %s", today)
    rule("Every order's measurement belongs to its customer and garment",
         "SELECT count(*) FROM orders o JOIN measurement_records m ON m.measurement_id = o.measurement_id WHERE m.customer_id <> o.customer_id OR lower(m.garment_type) <> lower(o.garment_type)")
    rule("An order never uses a measurement recorded after it", "SELECT count(*) FROM orders o JOIN measurement_records m ON m.measurement_id = o.measurement_id WHERE m.recorded_date > o.order_date")
    rule("Customers exist before their first order",
         "SELECT count(*) FROM customers c WHERE EXISTS (SELECT 1 FROM orders o JOIN order_stage_logs l ON l.order_id = o.order_id AND l.previous_stage IS NULL WHERE o.customer_id = c.customer_id AND l.changed_at < c.created_at)")
    rule("Each Ready event (first only) has exactly one simulated pickup text; nothing else was texted",
         """SELECT count(*) FROM orders o WHERE (SELECT count(*) FROM notification_logs n JOIN order_stage_logs l ON l.log_id = n.stage_log_id WHERE l.order_id = o.order_id)
            <> (CASE WHEN EXISTS (SELECT 1 FROM order_stage_logs l WHERE l.order_id = o.order_id AND l.new_stage = 'ready') THEN 1 ELSE 0 END)""")
    rule("Pickup texts are simulated, go to the customer's number and name the order",
         """SELECT count(*) FROM notification_logs n JOIN order_stage_logs l ON l.log_id = n.stage_log_id JOIN orders o ON o.order_id = l.order_id JOIN customers c ON c.customer_id = o.customer_id
            WHERE n.status <> 'simulated' OR n.recipient <> c.mobile_number OR n.message_text NOT LIKE '%ORD ' || o.order_id || ' is ready%' OR n.provider_message_id IS NOT NULL""")
    rule("All phone numbers start with 0900 (no real subscriber)", "SELECT count(*) FROM customers WHERE mobile_number NOT LIKE '0900%'")
    rule("Stock: the logs add up to every quantity", "SELECT count(*) FROM inventory_items i WHERE i.current_qty <> (SELECT coalesce(sum(quantity_changed), 0) FROM stock_logs s WHERE s.item_id = i.item_id)")
    rule("Stock: no material deductions or allocations were invented", "SELECT (SELECT count(*) FROM stock_logs WHERE action_type = 'deduct') + (SELECT count(*) FROM order_materials)")
    rule("Stock: last_updated is the time of the last log entry", "SELECT count(*) FROM inventory_items i WHERE i.last_updated <> (SELECT max(logged_at) FROM stock_logs s WHERE s.item_id = i.item_id)")
    rule("Tailors who moved an order are on their own order",
         "SELECT count(*) FROM order_stage_logs l JOIN users u ON u.user_id = l.user_id AND u.role = 'tailor' JOIN orders o ON o.order_id = l.order_id LEFT JOIN tailors t ON t.tailor_id = o.tailor_id WHERE t.user_id IS DISTINCT FROM u.user_id")
    rule("Every active tailor has an active tailor login", "SELECT count(*) FROM tailors t LEFT JOIN users u ON u.user_id = t.user_id WHERE t.is_active AND (u.user_id IS NULL OR u.role <> 'tailor' OR NOT u.is_active)")
    rule("Only the former tailor is inactive, and he has no open orders", "SELECT count(*) FROM tailors t WHERE NOT t.is_active AND (t.full_name <> %s OR EXISTS (SELECT 1 FROM orders o WHERE o.tailor_id = t.tailor_id AND o.stage <> 'claimed'))", INACTIVE_TAILOR)

    coverage("100 or so orders", "SELECT count(*) FROM orders", 90)
    coverage("About 50 customers", "SELECT count(*) FROM customers", 45)
    coverage("Bulk customers", "SELECT count(*) FROM customers WHERE customer_type = 'Bulk'", 8)
    coverage("Customers with no orders yet (new)", "SELECT count(*) FROM customers c WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id)", 3)
    coverage("Returning customers (3+ orders)", "SELECT count(*) FROM (SELECT customer_id FROM orders GROUP BY customer_id HAVING count(*) >= 3) s", 8)
    coverage("Customers with measurement history (a garment measured 2+ times)", "SELECT count(DISTINCT customer_id) FROM (SELECT customer_id FROM measurement_records GROUP BY customer_id, lower(garment_type), coalesce(size_label, '') HAVING count(*) >= 2) s", 5)
    coverage("Orders on an older measurement version than the current one", "SELECT count(*) FROM orders o JOIN measurement_records m ON m.measurement_id = o.measurement_id WHERE NOT m.is_current", 3)
    coverage("Standard garments", "SELECT count(*) FROM orders WHERE garment_type IN ('School Uniform', 'Barong', 'Polo', 'Pants', 'Dress')", 40)
    coverage("Custom garments", "SELECT count(*) FROM orders WHERE garment_type NOT IN ('School Uniform', 'Barong', 'Polo', 'Pants', 'Dress')", 10)
    coverage("Bulk orders without a measurement", "SELECT count(*) FROM orders o JOIN customers c ON c.customer_id = o.customer_id WHERE c.customer_type = 'Bulk' AND o.measurement_id IS NULL", 1)
    coverage("In Progress orders", "SELECT count(*) FROM orders WHERE stage = 'in_progress'", 25)
    coverage("Ready for Pickup orders", "SELECT count(*) FROM orders WHERE stage = 'ready'", 8)
    coverage("Claimed orders", "SELECT count(*) FROM orders WHERE stage = 'claimed'", 40)
    coverage("Unassigned open orders", "SELECT count(*) FROM orders WHERE tailor_id IS NULL AND stage = 'in_progress'", 5)
    coverage("Every active tailor has at least 4 open orders", "SELECT min(n) FROM (SELECT count(o.order_id) FILTER (WHERE o.stage <> 'claimed') AS n FROM tailors t LEFT JOIN orders o ON o.tailor_id = t.tailor_id WHERE t.is_active GROUP BY t.tailor_id) s", 4)
    coverage("Rush orders", "SELECT count(*) FROM orders WHERE is_rush", 10)
    coverage("Overdue open orders", "SELECT count(*) FROM orders WHERE stage <> 'claimed' AND due_date < %s", 5, today)
    coverage("Orders due today", "SELECT count(*) FROM orders WHERE stage <> 'claimed' AND due_date = %s", 3, today)
    coverage("Upcoming deadlines", "SELECT count(*) FROM orders WHERE stage <> 'claimed' AND due_date > %s", 15, today)
    coverage("An ordinary order is due before a later Rush order (same tailor)", "SELECT count(*) FROM orders a JOIN orders b ON a.tailor_id = b.tailor_id AND a.due_date < b.due_date WHERE a.stage <> 'claimed' AND b.stage <> 'claimed' AND NOT a.is_rush AND b.is_rush", 1)
    coverage("Unpaid open orders", "SELECT count(*) FROM orders o WHERE stage <> 'claimed' AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.order_id = o.order_id)", 4)
    coverage("Partially paid open orders", "SELECT count(*) FROM orders o WHERE stage <> 'claimed' AND (SELECT coalesce(sum(amount), 0) FROM payments p WHERE p.order_id = o.order_id) BETWEEN 0.01 AND o.total_price - 0.01", 10)
    coverage("Fully paid open orders", "SELECT count(*) FROM orders o WHERE stage <> 'claimed' AND (SELECT coalesce(sum(amount), 0) FROM payments p WHERE p.order_id = o.order_id) = o.total_price", 8)
    coverage("Ready orders with a balance to collect", "SELECT count(*) FROM orders o WHERE stage = 'ready' AND o.total_price > (SELECT coalesce(sum(amount), 0) FROM payments p WHERE p.order_id = o.order_id)", 3)
    coverage("Cash payments", "SELECT count(*) FROM payments WHERE payment_method = 'Cash'", 40)
    coverage("GCash payments", "SELECT count(*) FROM payments WHERE payment_method = 'GCash'", 40)
    coverage("Payments in the last 7 days (weekly report)", "SELECT count(*) FROM payments WHERE payment_date BETWEEN %s AND %s", 10, today - timedelta(days=6), today)
    coverage("Payments today (daily report)", "SELECT count(*) FROM payments WHERE payment_date = %s", 2, today)
    coverage("Orders claimed in the last 7 days", "SELECT count(*) FROM orders WHERE claimed_date BETWEEN %s AND %s", 8, today - timedelta(days=6), today)
    coverage("Orders claimed today", "SELECT count(*) FROM orders WHERE claimed_date = %s", 2, today)
    coverage("Orders created in the last 24 hours (the New badge)", "SELECT count(*) FROM order_stage_logs l JOIN orders o ON o.order_id = l.order_id WHERE l.previous_stage IS NULL AND o.stage <> 'claimed' AND l.changed_at > now() - interval '24 hours'", 3)
    coverage("Orders created earlier than 24 hours (no badge)", "SELECT count(*) FROM order_stage_logs l WHERE l.previous_stage IS NULL AND l.changed_at < now() - interval '24 hours'", 80)
    coverage("Orders sent back and made Ready again, or sent back after Ready", "SELECT count(*) FROM order_stage_logs WHERE previous_stage = 'ready' AND new_stage = 'in_progress'", 3)
    coverage("Low-stock items", "SELECT count(*) FROM inventory_items WHERE current_qty > 0 AND current_qty <= min_threshold", 3)
    coverage("Out-of-stock items", "SELECT count(*) FROM inventory_items WHERE current_qty = 0", 2)
    coverage("Items in stock", "SELECT count(*) FROM inventory_items WHERE current_qty > min_threshold", 15)
    coverage("Restock history", "SELECT count(*) FROM stock_logs WHERE action_type = 'restock'", 30)
    coverage("Adjustment history", "SELECT count(*) FROM stock_logs WHERE action_type = 'adjust'", 25)
    coverage("Simulated pickup notifications", "SELECT count(*) FROM notification_logs WHERE status = 'simulated'", 50)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--today", help="treat this date (YYYY-MM-DD) as today; the default is the real Asia/Manila date")
    parser.add_argument("--check", action="store_true", help="only run the integrity checks on the existing data")
    args = parser.parse_args()
    print("Working in " + describe(url_for_database(DEMO_DB)))
    now = datetime.now(TZ)
    today = date.fromisoformat(args.today) if args.today else now.date()
    if today != now.date():
        now = datetime.combine(today, time(18, 0), TZ)
        print("Note: %s is not today, so the New badge (database clock) will not show on any order." % today)

    with connect(DEMO_DB) as connection:
        if not args.check:
            filled = connection.execute("SELECT (SELECT count(*) FROM customers) + (SELECT count(*) FROM orders) + (SELECT count(*) FROM payments) + (SELECT count(*) FROM inventory_items)").fetchone()[0]
            if filled:
                sys.exit("%s already has business records, so nothing was changed. To start over: python scripts/init_database.py demo --recreate" % DEMO_DB)
            try:
                insert(connection, build(today, now))
                connection.commit()
            except psycopg.Error:
                connection.rollback()
                raise
        results = check(connection, today)
        counts = connection.execute("""SELECT (SELECT count(*) FROM users), (SELECT count(*) FROM tailors), (SELECT count(*) FROM customers), (SELECT count(*) FROM measurement_records),
                                              (SELECT count(*) FROM orders), (SELECT count(*) FROM payments), (SELECT count(*) FROM order_stage_logs), (SELECT count(*) FROM notification_logs),
                                              (SELECT count(*) FROM inventory_items), (SELECT count(*) FROM stock_logs)""").fetchone()
    print("Records in %s: users %d, tailors %d, customers %d, measurements %d, orders %d, payments %d, stage logs %d, notifications %d, materials %d, stock logs %d" % ((DEMO_DB,) + counts))
    failed = [r for r in results if not r[1]]
    for text, passed, detail in results:
        print("%s  %s  (%s)" % ("PASS" if passed else "FAIL", text, detail))
    print("\n%d of %d checks passed." % (len(results) - len(failed), len(results)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
