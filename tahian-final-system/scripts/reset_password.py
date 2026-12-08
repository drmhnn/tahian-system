"""Set a new password for an existing account. Run on the server from the project folder:
    python scripts/reset_password.py
"""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import psycopg
from werkzeug.security import generate_password_hash

from config import Config
from dbtools import describe
from create_user import MIN_PASSWORD_LENGTH


def main():
    print("Reset a password in " + describe(Config.DATABASE_URL))
    username = input("Username: ").strip().lower()
    password = getpass.getpass("New password (hidden): ")
    if len(password) < MIN_PASSWORD_LENGTH:
        sys.exit("Password must be at least %d characters." % MIN_PASSWORD_LENGTH)
    if password != getpass.getpass("Repeat password: "):
        sys.exit("The passwords do not match. Nothing was changed.")

    with psycopg.connect(Config.DATABASE_URL) as connection:
        result = connection.execute(
            "UPDATE users SET password_hash = %s WHERE username = %s",
            (generate_password_hash(password, method="pbkdf2:sha256"), username),
        )
        if result.rowcount == 0:
            sys.exit("No account with that username. Nothing was changed.")
        connection.commit()
    print("Password changed for", username)


if __name__ == "__main__":
    main()
