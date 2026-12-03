"""Shared test setup. The tests run against your tahian_db (seeded with the demo data).
Phase 1 tests only read data; the one test that creates a temporary account deletes it.

Set DATABASE_URL (in .env or the terminal) before running:  python -m pytest"""
import os

import psycopg
import pytest

from app import create_app
from views import auth

DEMO_PASSWORD = "TahiAN-demo-2026!"


@pytest.fixture()
def app():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret-key-not-for-real-use",
        "DEMO_DATE": "2026-10-28",  # the seed data is built around this date
    })
    auth.failed_logins.clear()
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


def get_csrf(client, url="/login"):
    """Open a page and read the CSRF token that the server placed in the session."""
    client.get(url)
    with client.session_transaction() as session:
        return session["csrf_token"]


def login(client, username, password=DEMO_PASSWORD, **extra):
    token = get_csrf(client)
    return client.post("/login", data={"username": username, "password": password, "csrf_token": token}, **extra)


@pytest.fixture()
def db_connection(app):
    connection = psycopg.connect(app.config["DATABASE_URL"])
    yield connection
    connection.close()


# ---------------------------------------------------------------- helpers for Phase 2 tests

TABLES_WITH_NEW_ROWS = [  # (table, id column), children before parents
    ("notification_logs", "notification_id"), ("order_stage_logs", "log_id"), ("payments", "payment_id"),
    ("stock_logs", "log_id"),
    ("orders", "order_id"), ("measurement_records", "measurement_id"), ("customers", "customer_id"),
    ("inventory_items", "item_id"), ("tailors", "tailor_id"),
]


@pytest.fixture()
def clean_db(app):
    """Remember the highest id of every table, and delete everything created after it when the test ends.
    This keeps the seeded demo data exactly as it was (database/verify.sql still passes)."""
    connection = psycopg.connect(app.config["DATABASE_URL"], autocommit=True)
    marks = {}
    for table, column in TABLES_WITH_NEW_ROWS:
        try:
            marks[(table, column)] = connection.execute(f"SELECT coalesce(max({column}), 0) FROM {table}").fetchone()[0]
        except psycopg.Error:
            marks[(table, column)] = None
    yield
    for table, column in TABLES_WITH_NEW_ROWS:
        if marks[(table, column)] is not None:
            connection.execute(f"DELETE FROM {table} WHERE {column} > %s", (marks[(table, column)],))
    connection.close()


def csrf(client):
    """The CSRF token of the page the test is currently logged in on."""
    client.get("/", follow_redirects=True)      # any page makes the server create the token
    with client.session_transaction() as session:
        return session["csrf_token"]


def post(client, url, data=None, **extra):
    """POST a form the way the browser does, including the CSRF token."""
    data = dict(data or {})
    data["csrf_token"] = csrf(client)
    return client.post(url, data=data, **extra)
