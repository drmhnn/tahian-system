"""Helpers shared by the database set-up scripts (init_database.py, create_demo_accounts.py, seed_demo.py).

The scripts choose the database by NAME, never by whatever DATABASE_URL happens to point at, so running one of them
while .env still points at your development database cannot change tahian_db."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from config import Config

ROOT = Path(__file__).resolve().parent.parent
DEMO_DB = "tahian_demo_db"
PRODUCTION_DB = "tahian_production_db"
TARGETS = {"demo": DEMO_DB, "production": PRODUCTION_DB}


def server_login():
    """The PostgreSQL login from DATABASE_URL (it must be allowed to create databases, for example postgres)."""
    if not Config.DATABASE_URL:
        sys.exit("DATABASE_URL is empty. Copy .env.example to .env and fill it in (see docs/DATABASE-SETUP.md).")
    return Config.DATABASE_URL


def url_for_database(name):
    """The same server and login as DATABASE_URL, but another database name."""
    return make_conninfo(server_login(), dbname=name)


def connect(name, **options):
    try:
        return psycopg.connect(url_for_database(name), **options)
    except psycopg.Error as problem:
        sys.exit("Cannot connect to the database %s: %s" % (name, str(problem).strip()))


def describe(url):
    """'database tahian_db on localhost:5432 as postgres' (no password), for the line the scripts print first."""
    info = conninfo_to_dict(url)
    return "database %s on %s:%s as %s" % (info.get("dbname", "?"), info.get("host", "localhost"), info.get("port", "5432"), info.get("user", "?"))
