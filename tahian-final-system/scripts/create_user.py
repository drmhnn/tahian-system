"""Create a TahiAN login account (there is no public registration).

Run on the server by the shop owner or the developer, from the project folder:
    python scripts/create_user.py

The password is typed hidden and is stored only as a salted hash."""
import getpass
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so "config" can be imported

import psycopg
from werkzeug.security import generate_password_hash

from config import Config
from dbtools import describe

ROLES = ("owner", "staff", "tailor")
MIN_PASSWORD_LENGTH = 10


def check_inputs(username, full_name, role, password):
    """Return a list of problems. An empty list means everything is valid."""
    problems = []
    if not re.fullmatch(r"[a-z0-9_.-]{3,50}", username):
        problems.append("Username must be 3-50 characters: lowercase letters, numbers, . _ -")
    if not full_name.strip():
        problems.append("Full name is required.")
    if role not in ROLES:
        problems.append("Role must be owner, staff or tailor.")
    if len(password) < MIN_PASSWORD_LENGTH:
        problems.append("Password must be at least %d characters." % MIN_PASSWORD_LENGTH)
    if password.lower() == username:
        problems.append("Password must not be the same as the username.")
    return problems


def create_user(connection, username, full_name, role, password, create_tailor_entry=False):
    """Insert the account (and the tailor roster entry, if asked) in ONE transaction."""
    problems = check_inputs(username, full_name, role, password)
    if problems:
        raise ValueError(" ".join(problems))

    password_hash = generate_password_hash(password, method="pbkdf2:sha256")
    row = connection.execute(
        "INSERT INTO users (username, password_hash, full_name, role) VALUES (%s, %s, %s, %s) RETURNING user_id",
        (username, password_hash, full_name.strip(), role),
    ).fetchone()
    user_id = row[0] if isinstance(row, tuple) else row["user_id"]

    if role == "tailor" and create_tailor_entry:
        connection.execute(
            "INSERT INTO tailors (user_id, full_name) VALUES (%s, %s)",
            (user_id, full_name.strip()),
        )
    connection.commit()
    return user_id


def main():
    print("Create a TahiAN account in " + describe(Config.DATABASE_URL))
    username = input("Username (lowercase): ").strip().lower()
    full_name = input("Full name: ").strip()
    role = input("Role (owner / staff / tailor): ").strip().lower()
    make_tailor = False
    if role == "tailor":
        make_tailor = input("Also add this person to the tailor roster? (y/n): ").strip().lower() == "y"
    password = getpass.getpass("Password (hidden): ")
    if password != getpass.getpass("Repeat password: "):
        sys.exit("The passwords do not match. Nothing was saved.")

    try:
        with psycopg.connect(Config.DATABASE_URL) as connection:
            user_id = create_user(connection, username, full_name, role, password, make_tailor)
    except ValueError as problem:
        sys.exit("Not saved: %s" % problem)
    except psycopg.errors.UniqueViolation:
        sys.exit("Not saved: that username (or tailor link) already exists.")
    print("Account created: %s (user_id %s)" % (username, user_id))


if __name__ == "__main__":
    main()
