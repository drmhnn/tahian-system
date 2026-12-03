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
