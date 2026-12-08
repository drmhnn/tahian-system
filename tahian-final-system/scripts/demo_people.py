"""The fictional people of the demonstration database. Shared by create_demo_accounts.py and seed_demo.py.
All names are invented. Usernames start with demo_ so they are easy to tell apart from real accounts."""

# (username, full name, role). Every tailor account also becomes a tailor in the roster (linked by user_id).
DEMO_ACCOUNTS = [
    ("demo_owner", "Elena Marquez", "owner"),
    ("demo_staff1", "Camille Andrada", "staff"),
    ("demo_staff2", "Paolo Gutierrez", "staff"),
    ("demo_tailor1", "Ernesto Bautista", "tailor"),
    ("demo_tailor2", "Marites Santiago", "tailor"),
    ("demo_tailor3", "Rolando Cabrera", "tailor"),
    ("demo_tailor4", "Josefina Reyes", "tailor"),
    ("demo_tailor5", "Danilo Ramos", "tailor"),
]
# A former tailor with no login: still named on his old orders, hidden from new assignments.
INACTIVE_TAILOR = "Virgilio Aquino"
