"""Database connection helpers.

One connection is opened per web request and closed when the request ends.
psycopg starts a transaction automatically on the first query. Code that changes data
must call commit() when every step succeeded. If an error happens, or commit() is never
called, closing the connection undoes (rolls back) everything from that request."""
import psycopg
from psycopg.rows import dict_row
from flask import current_app, g


def get_db():
    """Return this request's database connection (open it on first use)."""
    if "db" not in g:
        g.db = psycopg.connect(current_app.config["DATABASE_URL"], row_factory=dict_row)
    return g.db


def close_db(error=None):
    """Called by Flask at the end of every request."""
    db = g.pop("db", None)
    if db is not None:
        db.rollback()  # does nothing if commit() already ran
        db.close()


def query_all(sql, params=()):
    """Run a SELECT and return every row as a dictionary."""
    return get_db().execute(sql, params).fetchall()


def query_one(sql, params=()):
    """Run a SELECT and return the first row, or None when nothing matches."""
    return get_db().execute(sql, params).fetchone()


def execute(sql, params=()):
    """Run an INSERT/UPDATE. The caller decides when to commit."""
    return get_db().execute(sql, params)


def commit():
    get_db().commit()


def rollback():
    get_db().rollback()
