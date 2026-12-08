"""Database set-up tooling: clean production initialisation, the demonstration seed and its integrity checks, and TAHIAN_ENV_FILE.

These tests build a throw-away database called tahian_pytest_setup on the same PostgreSQL server as DATABASE_URL and drop it afterwards.
They never create tahian_demo_db or tahian_production_db. If the login in DATABASE_URL may not create databases they are skipped."""
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from werkzeug.security import check_password_hash

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import seed_demo  # noqa: E402
from create_user import check_inputs, create_user  # noqa: E402
from dbtools import connect  # noqa: E402
from demo_people import DEMO_ACCOUNTS, INACTIVE_TAILOR  # noqa: E402
from init_database import initialize, public_tables  # noqa: E402

SCRATCH = "tahian_pytest_setup"
BUSINESS_TABLES = ["customers", "measurement_records", "orders", "payments", "inventory_items", "stock_logs", "order_materials", "order_stage_logs",
                   "notification_logs", "tailors", "users"]


def drop_scratch():
    with connect("postgres", autocommit=True) as server:
        server.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(SCRATCH)))


@pytest.fixture()
def scratch():
    """A new, empty database with the real schema.sql applied (what init_database.py does for the demo and production names)."""
    try:
        drop_scratch()
        initialize(SCRATCH)
    except (psycopg.Error, SystemExit) as problem:
        pytest.skip("this database login cannot create databases (%s)" % str(problem)[:60])
    yield SCRATCH
    drop_scratch()


@pytest.fixture()
def seeded(scratch):
    """The scratch database with the demonstration accounts and the full demonstration data."""
    now = datetime.now(seed_demo.TZ)
    with connect(scratch) as connection:
        for username, full_name, role in DEMO_ACCOUNTS:
            create_user(connection, username, full_name, role, "Only-for-this-test-1", create_tailor_entry=(role == "tailor"))
        seed_demo.insert(connection, seed_demo.build(now.date(), now))
        connection.commit()
    return scratch, now.date()


def test_production_initialisation_has_every_table_and_no_records(scratch):
    with connect(scratch) as connection:
        tables = public_tables(connection)
        assert len(tables) == 11
        for table in BUSINESS_TABLES:
            assert connection.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))).fetchone()[0] == 0, table
        with pytest.raises(SystemExit):                       # a second run must not touch a database that already has tables
            initialize(SCRATCH)


def test_new_schema_already_contains_what_the_migrations_add(scratch):
    with connect(scratch) as connection:
        one = lambda query: connection.execute(query).fetchone()[0]
        assert one("SELECT column_default FROM information_schema.columns WHERE table_name = 'orders' AND column_name = 'stage'").startswith("'in_progress'")      # 002
        assert one("SELECT count(*) FROM information_schema.columns WHERE table_name = 'order_stage_logs' AND column_name IN ('legacy_previous_stage', 'legacy_new_stage')") == 2
        assert one("SELECT count(*) FROM pg_constraint WHERE conname IN ('stage_logs_new_stage_check', 'stage_logs_previous_stage_check', 'stage_logs_real_change_check')") == 3
        assert one("SELECT count(*) FROM information_schema.columns WHERE table_name = 'notification_logs' AND column_name IN ('message_text', 'retryable')") == 2   # 003
        assert one("SELECT is_nullable FROM information_schema.columns WHERE table_name = 'notification_logs' AND column_name = 'recipient'") == "YES"


def test_demonstration_data_is_internally_consistent(seeded):
    name, today = seeded
    with connect(name) as connection:
        results = seed_demo.check(connection, today)
        failed = [(text, detail) for text, passed, detail in results if not passed]
        assert failed == [] and len(results) >= 55
        counts = {t: connection.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(t))).fetchone()[0] for t in BUSINESS_TABLES}
    assert counts["orders"] == 100 and counts["customers"] == 50 and counts["inventory_items"] == 25 and counts["tailors"] == 6
    assert counts["users"] == len(DEMO_ACCOUNTS) and counts["order_materials"] == 0


def test_every_tailor_account_is_linked_to_the_right_tailor_and_orders(seeded):
    name, _ = seeded
    with connect(name) as connection:
        rows = connection.execute("""SELECT u.username, u.full_name, t.full_name, t.is_active, t.user_id FROM tailors t LEFT JOIN users u ON u.user_id = t.user_id ORDER BY t.tailor_id""").fetchall()
        assert [r for r in rows if r[0]] == [(u, n, n, True, connection.execute("SELECT user_id FROM users WHERE username = %s", (u,)).fetchone()[0])
                                            for u, n, role in DEMO_ACCOUNTS if role == "tailor"]
        assert [r[2] for r in rows if not r[3]] == [INACTIVE_TAILOR]
        # a tailor's login sees exactly the orders assigned to that tailor's roster entry
        assert connection.execute("SELECT count(*) FROM orders o JOIN tailors t ON t.tailor_id = o.tailor_id LEFT JOIN users u ON u.user_id = t.user_id WHERE t.is_active AND u.role <> 'tailor'").fetchone()[0] == 0
        # passwords are stored as hashes made by the application's own method
        stored = connection.execute("SELECT password_hash FROM users WHERE username = 'demo_owner'").fetchone()[0]
        assert stored.startswith("pbkdf2:sha256:") and "Only-for-this-test-1" not in stored and check_password_hash(stored, "Only-for-this-test-1")


def test_demonstration_data_is_reproducible():
    now = datetime(2026, 12, 12, 10, 0, tzinfo=seed_demo.TZ)
    first, second = seed_demo.build(now.date(), now), seed_demo.build(now.date(), now)
    assert repr(first) == repr(second)
    assert repr(seed_demo.build(now.date(), now)) != repr(seed_demo.build(now.date().replace(day=11), now.replace(day=11)))      # the dates follow "today"


def test_the_integrity_checks_really_catch_damage(seeded):
    name, today = seeded
    damage = {"a payment kind": "UPDATE payments SET payment_kind = 'partial' WHERE payment_id = (SELECT min(payment_id) FROM payments WHERE payment_kind = 'full')",
              "a stock total": "UPDATE inventory_items SET current_qty = current_qty + 1 WHERE item_id = 1",
              "a pickup text": "DELETE FROM notification_logs WHERE notification_id = (SELECT min(notification_id) FROM notification_logs)",
              "a real-looking number": "UPDATE customers SET mobile_number = '09171234567' WHERE customer_id = 1"}
    for what, statement in damage.items():
        with connect(name) as connection:
            connection.execute(statement)
            assert [t for t, passed, d in seed_demo.check(connection, today) if not passed], what + " was not noticed"
            connection.rollback()


def test_no_real_phone_numbers_and_no_sms_were_sent(seeded):
    name, _ = seeded
    with connect(name) as connection:
        assert connection.execute("SELECT count(*) FROM customers WHERE mobile_number NOT LIKE '0900%'").fetchone()[0] == 0
        assert connection.execute("SELECT count(*) FROM tailors WHERE contact IS NOT NULL AND contact NOT LIKE '0900%'").fetchone()[0] == 0
        assert {row[0] for row in connection.execute("SELECT DISTINCT status FROM notification_logs")} == {"simulated"}
        assert connection.execute("SELECT count(*) FROM notification_logs WHERE provider_message_id IS NOT NULL").fetchone()[0] == 0


def test_demo_account_list_follows_the_account_rules():
    names = [username for username, _, _ in DEMO_ACCOUNTS]
    assert len(set(names)) == len(names) and all(n.startswith("demo_") for n in names)
    assert [role for _, _, role in DEMO_ACCOUNTS].count("owner") == 1 and [role for _, _, role in DEMO_ACCOUNTS].count("tailor") >= 3
    for username, full_name, role in DEMO_ACCOUNTS:
        assert check_inputs(username, full_name, role, "a-long-enough-password") == []


def test_settings_file_can_be_chosen_without_editing_dot_env(tmp_path):
    chosen = tmp_path / "chosen.env"
    chosen.write_text("DATABASE_URL=postgresql://example/chosen_db\nSECRET_KEY=from-chosen-file\n")
    env = {**os.environ, "TAHIAN_ENV_FILE": str(chosen), "DATABASE_URL": "postgresql://example/already_set"}
    out = subprocess.run([sys.executable, "-c", "import config; print(config.Config.DATABASE_URL)"], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "postgresql://example/chosen_db"          # the chosen file wins over a value already in the environment
    env.pop("TAHIAN_ENV_FILE")
    out = subprocess.run([sys.executable, "-c", "import config; print(config.Config.DATABASE_URL)"], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "postgresql://example/already_set"        # without it nothing changes
