"""Create a NEW, empty TahiAN database and give it the complete current schema (database/schema.sql).

    python scripts/init_database.py demo          -> tahian_demo_db        (then seed it: scripts/seed_demo.py)
    python scripts/init_database.py production    -> tahian_production_db  (stays empty: no fictional records)

schema.sql already contains everything that migrations 002 and 003 add, so no migration is run here.
The script only ever creates a database. It stops if the database already has tables, and it never touches tahian_db.
Only the demonstration database can be rebuilt:   python scripts/init_database.py demo --recreate"""
import argparse
import sys

from psycopg import sql

from dbtools import DEMO_DB, ROOT, TARGETS, connect, describe, url_for_database


def public_tables(connection):
    return [row[0] for row in connection.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")]


def initialize(name, recreate=False, confirm=input):
    """Create database `name` (if missing) and apply schema.sql to it. Returns the number of tables created."""
    with connect("postgres", autocommit=True) as server:
        exists = server.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone() is not None
        if exists and recreate:
            if confirm("This DELETES everything in %s. Type the database name to continue: " % name).strip() != name:
                sys.exit("Nothing was changed.")
            server.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
            exists = False
        if not exists:
            server.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
            print("Created database", name)
    with connect(name, autocommit=True) as connection:
        if public_tables(connection):
            sys.exit("%s already has tables, so nothing was changed. (Demonstration database only: add --recreate to rebuild it.)" % name)
        connection.execute((ROOT / "database" / "schema.sql").read_text(encoding="utf-8"))
        count = len(public_tables(connection))
    print("Applied database/schema.sql: %d tables in %s." % (count, name))
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("target", choices=sorted(TARGETS))
    parser.add_argument("--recreate", action="store_true", help="demo only: drop and rebuild tahian_demo_db (asks you to type its name)")
    args = parser.parse_args()
    name = TARGETS[args.target]
    if args.recreate and name != DEMO_DB:
        sys.exit("Only the demonstration database can be recreated. For anything else, use pgAdmin on purpose.")
    print("Working in " + describe(url_for_database(name)))
    initialize(name, args.recreate)
    if args.target == "demo":
        print("\nNext: python scripts/create_demo_accounts.py   then   python scripts/seed_demo.py")
    else:
        print("\nNext: create the first Owner with  python scripts/create_user.py  (see docs/DATABASE-SETUP.md, 'Clean production database').")


if __name__ == "__main__":
    main()
