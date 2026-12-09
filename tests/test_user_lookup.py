import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "examples"))

from user_lookup import find_user, is_admin  # noqa: E402


def _db(tmp_path):
    path = str(tmp_path / "u.db")
    with sqlite3.connect(path) as c:
        c.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)")
        c.execute("INSERT INTO users (name) VALUES ('alice')")
    return path


def test_find_user_found_and_not_found(tmp_path):
    db = _db(tmp_path)
    assert find_user(db, "alice") == (1, "alice")
    assert find_user(db, "bob") is None


def test_find_user_is_not_injectable(tmp_path):
    assert find_user(_db(tmp_path), "' OR '1'='1") is None


def test_is_admin(monkeypatch):
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    assert is_admin("x") is False
    monkeypatch.setenv("ADMIN_PASSWORD", "s3cret")
    assert is_admin("s3cret") is True
    assert is_admin("nope") is False
