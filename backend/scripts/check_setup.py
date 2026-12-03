"""Checks that TahiAN can reach its database and that the tables are there.
Read-only: it never changes data.   Run:  python scripts/check_setup.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import psycopg

from config import Config

EXPECTED_TABLES = [
    "users", "customers", "tailors", "measurement_records", "orders", "payments",
    "inventory_items", "stock_logs", "order_stage_logs", "notification_logs", "order_materials",
]


def main():
    if not Config.DATABASE_URL or not Config.SECRET_KEY:
        sys.exit("DATABASE_URL and SECRET_KEY must be set in your .env file.")
    try:
        connection = psycopg.connect(Config.DATABASE_URL)
    except psycopg.Error as problem:
        sys.exit("Cannot connect to the database: %s" % problem)

    with connection:
        found = [row[0] for row in connection.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'").fetchall()]
        missing = [name for name in EXPECTED_TABLES if name not in found]
        print("Connected to PostgreSQL.")
        print("Tables found: %d of %d" % (len(EXPECTED_TABLES) - len(missing), len(EXPECTED_TABLES)))
        if missing:
            sys.exit("Missing tables: " + ", ".join(missing) + "  (run database/schema.sql first)")

        owners = connection.execute("SELECT count(*) FROM users WHERE role = 'owner' AND is_active").fetchone()[0]
        print("Active owner accounts:", owners)
        demo = connection.execute(
            "SELECT username FROM users WHERE username LIKE 'demo\\_%' AND is_active ORDER BY username").fetchall()
        if demo:
            print("\nWARNING: demo accounts with a publicly known password are still active:")
            print("  " + ", ".join(row[0] for row in demo))
            print("  Fine for local practice. Before real use, create your own owner account and run:")
            print("  UPDATE users SET is_active = false WHERE username LIKE 'demo\\_%';")
    print("\nSetup check finished.")


if __name__ == "__main__":
    main()
