-- TahiAN | Migration 001 (OPTIONAL) | Non-destructive: only adds a database login.
-- Creates a limited login for the Flask app, so DATABASE_URL does not need the
-- all-powerful "postgres" account. The app login can read, add and update rows but
-- can NOT delete rows, drop tables or change the schema.
--
-- Before running: replace CHANGE_ME_TO_A_LONG_PASSWORD below with your own password
-- (and use the same password in DATABASE_URL in your .env file).
-- Run once in pgAdmin Query Tool while connected to tahian_db.
-- Does not touch any existing data. Safe to run again after you change the password text.

DO $$
BEGIN
    IF current_database() <> 'tahian_db' THEN
        RAISE EXCEPTION 'Select tahian_db before running this script';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tahian_app') THEN
        CREATE ROLE tahian_app LOGIN PASSWORD 'CHANGE_ME_TO_A_LONG_PASSWORD';
    END IF;
END $$;

GRANT CONNECT ON DATABASE tahian_db TO tahian_app;
GRANT USAGE ON SCHEMA public TO tahian_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO tahian_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO tahian_app;
-- Tables added by later migrations need the same GRANT lines.
