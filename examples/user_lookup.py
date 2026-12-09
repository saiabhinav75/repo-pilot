"""Example: safe user lookup and admin check (fixed version of the smoke-test PR)."""

import hmac
import os
import sqlite3
from contextlib import closing


def find_user(db_path: str, name: str) -> tuple | None:
    """Return the (id, name) row for `name`, or None if there is no such user."""
    with closing(sqlite3.connect(db_path)) as conn:
        return conn.execute("SELECT id, name FROM users WHERE name = ?", (name,)).fetchone()


def is_admin(password: str) -> bool:
    """Constant-time check against the ADMIN_PASSWORD env var; False if it is unset."""
    expected = os.environ.get("ADMIN_PASSWORD")
    if not expected:
        return False
    return hmac.compare_digest(password.encode(), expected.encode())
