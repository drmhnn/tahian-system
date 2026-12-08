"""Database helpers. One connection per web request. psycopg starts a transaction on the first query;
nothing is saved until commit() is called, and closing the connection without commit() undoes the request's changes."""
import psycopg
from flask import current_app, g
from psycopg.rows import dict_row


def get_db():
    if "db" not in g:
        g.db = psycopg.connect(current_app.config["DATABASE_URL"], row_factory=dict_row)
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.rollback()
        db.close()


def query_all(sql, params=()):
    return get_db().execute(sql, params).fetchall()


def query_one(sql, params=()):
    return get_db().execute(sql, params).fetchone()


def execute(sql, params=()):
    return get_db().execute(sql, params)


def commit():
    get_db().commit()


def rollback():
    get_db().rollback()
