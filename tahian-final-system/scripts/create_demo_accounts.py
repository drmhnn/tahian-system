"""Create the demonstration accounts in tahian_demo_db (an Owner, two Staff and five Tailors, see demo_people.py).

    python scripts/create_demo_accounts.py                    a different random password for each account
    python scripts/create_demo_accounts.py --shared-password  you type one password (hidden) and every account uses it

Passwords are never printed. Generated ones are written to demo-accounts.private.txt (ignored by git, keep it to yourselves),
so nothing secret appears on screen while recording. Every password is stored only as a salted hash, by the same
create_user() function that the real account script uses. An account that already exists is left as it is.
Forgot one? python scripts/reset_password.py (with TAHIAN_ENV_FILE pointing at the demo settings, see docs/DATABASE-SETUP.md)."""
import argparse
import getpass
import os
import secrets
import sys

import psycopg

from create_user import MIN_PASSWORD_LENGTH, create_user
from dbtools import DEMO_DB, ROOT, connect, describe, url_for_database
from demo_people import DEMO_ACCOUNTS

PRIVATE_FILE = ROOT / "demo-accounts.private.txt"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--shared-password", action="store_true", help="type one password for all accounts instead of generating them")
    args = parser.parse_args()

    print("Working in " + describe(url_for_database(DEMO_DB)))
    shared = None
    if args.shared_password:
        shared = getpass.getpass("Password for ALL demonstration accounts (hidden, at least %d characters): " % MIN_PASSWORD_LENGTH)
        if shared != getpass.getpass("Repeat password: "):
            sys.exit("The passwords do not match. Nothing was saved.")

    lines, made = [], 0
    with connect(DEMO_DB) as connection:
        for username, full_name, role in DEMO_ACCOUNTS:
            if connection.execute("SELECT 1 FROM users WHERE username = %s", (username,)).fetchone():
                print("kept     %-14s (already exists)" % username)
                continue
            password = shared or secrets.token_urlsafe(12)
            try:
                create_user(connection, username, full_name, role, password, create_tailor_entry=(role == "tailor"))
            except (ValueError, psycopg.Error) as problem:
                connection.rollback()
                sys.exit("Not saved (%s): %s" % (username, problem))
            made += 1
            print("created  %-14s %-8s %s" % (username, role, full_name))
            lines.append("%-14s %-8s %-18s %s" % (username, role, full_name, "(the shared password you typed)" if shared else password))

    if lines:
        header = ["TahiAN demonstration accounts (tahian_demo_db). PRIVATE: do not commit, do not show in the recording.", ""]
        with open(PRIVATE_FILE, "a", encoding="utf-8") as handle:
            handle.write("\n".join(header + lines) + "\n\n")
        try:
            os.chmod(PRIVATE_FILE, 0o600)       # owner-only where the system supports it (Windows ignores this)
        except OSError:
            pass
        print("\n%d account(s) created. Passwords are in %s (not shown here)." % (made, PRIVATE_FILE.name))
    print("Next: python scripts/seed_demo.py")


if __name__ == "__main__":
    main()
