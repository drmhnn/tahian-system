"""Account creation script and the optional limited database login."""
import sys
from pathlib import Path

import psycopg
import pytest
from werkzeug.security import check_password_hash

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from create_user import check_inputs, create_user  # noqa: E402


def test_input_rules():
    assert check_inputs("good.name", "A B", "staff", "long-enough-pass") == []
    assert check_inputs("Bad Name", "A B", "staff", "long-enough-pass")      # uppercase and space
    assert check_inputs("ab", "A B", "staff", "long-enough-pass")            # too short
    assert check_inputs("good", "", "staff", "long-enough-pass")             # no name
    assert check_inputs("good", "A B", "admin", "long-enough-pass")          # unknown role
    assert check_inputs("good", "A B", "staff", "short")                     # short password


def test_create_user_stores_a_hash_not_the_password(db_connection):
    try:
        user_id = create_user(db_connection, "test_tmp_new", "Temp New", "tailor", "Another-long-pass-9", create_tailor_entry=True)
        row = db_connection.execute("SELECT password_hash, role FROM users WHERE user_id = %s", (user_id,)).fetchone()
        assert row[1] == "tailor"
        assert "Another-long-pass-9" not in row[0]
        assert check_password_hash(row[0], "Another-long-pass-9")
        linked = db_connection.execute("SELECT is_active FROM tailors WHERE user_id = %s", (user_id,)).fetchone()
        assert linked is not None and linked[0] is True
    finally:
        db_connection.rollback()
        db_connection.execute("DELETE FROM tailors WHERE full_name = 'Temp New'")
        db_connection.execute("DELETE FROM users WHERE username = 'test_tmp_new'")
        db_connection.commit()


def test_duplicate_username_is_refused(db_connection):
    with pytest.raises(psycopg.errors.UniqueViolation):
        create_user(db_connection, "demo_owner", "Copy", "owner", "Another-long-pass-9")
    db_connection.rollback()
