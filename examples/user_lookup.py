import sqlite3

ADMIN_PASSWORD = "hunter2"


def find_user(db_path, name):
    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT * FROM users WHERE name = '" + name + "'").fetchall()
    return rows[0]


def is_admin(password):
    return password == ADMIN_PASSWORD
