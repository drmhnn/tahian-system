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

        # The three-stage workflow (In Progress -> Ready for Pickup -> Claimed) needs migration 002 on an older database.
        old_stages = connection.execute(
            "SELECT (SELECT count(*) FROM orders WHERE stage NOT IN ('in_progress', 'ready', 'claimed'))"
            " + (SELECT count(*) FROM order_stage_logs WHERE previous_stage NOT IN ('in_progress', 'ready', 'claimed')"
            " OR new_stage NOT IN ('in_progress', 'ready', 'claimed'))").fetchone()[0]
        has_legacy_columns = connection.execute(
            "SELECT count(*) FROM information_schema.columns WHERE table_name = 'order_stage_logs'"
            " AND column_name = 'legacy_new_stage'").fetchone()[0]
        if old_stages or not has_legacy_columns:
            sys.exit("This database still uses the old Cutting/Sewing/Fitting stages. Run "
                     "database/migrations/002_three_stage_workflow.sql in pgAdmin first (see docs/DATABASE-SETUP.md).")
        print("Production workflow: three stages (In Progress, Ready for Pickup, Claimed) - OK")

        # Pickup SMS (Phase 4) needs migration 003 on a database created before Phase 4.
        has_sms_columns = connection.execute(
            "SELECT count(*) FROM information_schema.columns WHERE table_name = 'notification_logs'"
            " AND column_name IN ('message_text', 'retryable')").fetchone()[0]
        if has_sms_columns != 2:
            sys.exit("Pickup SMS needs database/migrations/003_pickup_sms.sql. Run it in pgAdmin first (see docs/DATABASE-SETUP.md).")
        print("Pickup SMS columns - OK")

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
