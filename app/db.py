import os
import sqlite3
from contextlib import contextmanager

from app.exceptions import GroupNotFound

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS groups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS members (
        group_id INTEGER,
        name TEXT,
        position INTEGER
    )""",
    """CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER,
        payer TEXT,
        amount TEXT,
        description TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS expense_shares (
        expense_id INTEGER,
        name TEXT,
        position INTEGER
    )""",
)

# SQLite ids are signed 64-bit integers. A larger id cannot exist,
# and binding one would overflow the driver.
_MAX_ID = 2**63 - 1

_MEMBERS_SQL = "SELECT name FROM members WHERE group_id = ? ORDER BY position"
_EXPENSES_SQL = "SELECT id, payer, amount, description FROM expenses WHERE group_id = ? ORDER BY id"
_SHARES_SQL = (
    "SELECT s.expense_id, s.name FROM expense_shares AS s "
    "JOIN expenses AS e ON e.id = s.expense_id "
    "WHERE e.group_id = ? ORDER BY s.expense_id, s.position"
)


def get_conn():
    path = os.getenv("SPLITBILL_DB", os.getenv("DB_PATH", "splitbill.db"))
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        for statement in _SCHEMA:
            conn.execute(statement)
    except Exception:
        conn.close()
        raise
    return conn


@contextmanager
def connection():
    """Yield a connection that commits on success, rolls back on any error, and is always closed.

    Closing matters: an abandoned connection holding a write transaction keeps the database locked.
    """
    conn = get_conn()
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def insert_group(name, participants):
    with connection() as conn:
        group_id = conn.execute("INSERT INTO groups (name) VALUES (?)", (name,)).lastrowid
        conn.executemany(
            "INSERT INTO members (group_id, name, position) VALUES (?, ?, ?)",
            [(group_id, person, index) for index, person in enumerate(participants)],
        )
    return group_id


def get_group(group_id):
    if not 0 < group_id <= _MAX_ID:
        return None
    with connection() as conn:
        row = conn.execute("SELECT id, name FROM groups WHERE id = ?", (group_id,)).fetchone()
        if row is None:
            return None
        members = conn.execute(_MEMBERS_SQL, (group_id,)).fetchall()
    participants = [item["name"] for item in members]
    return {"id": row["id"], "name": row["name"], "participants": participants}


def require_group(group_id):
    """Return the group, or raise GroupNotFound so the route answers 404."""
    group = get_group(group_id)
    if group is None:
        raise GroupNotFound(f"group {group_id} does not exist")
    return group


def insert_expense(group_id, payer, amount, description, participants):
    with connection() as conn:
        expense_id = conn.execute(
            "INSERT INTO expenses (group_id, payer, amount, description) VALUES (?, ?, ?, ?)",
            (group_id, payer, amount, description),
        ).lastrowid
        conn.executemany(
            "INSERT INTO expense_shares (expense_id, name, position) VALUES (?, ?, ?)",
            [(expense_id, person, index) for index, person in enumerate(participants)],
        )
    return expense_id


def list_expenses(group_id):
    with connection() as conn:
        rows = conn.execute(_EXPENSES_SQL, (group_id,)).fetchall()
        shares = conn.execute(_SHARES_SQL, (group_id,)).fetchall()
    names = {}
    for share in shares:
        names.setdefault(share["expense_id"], []).append(share["name"])
    return [
        {
            "id": row["id"],
            "payer": row["payer"],
            "amount": row["amount"],
            "description": row["description"],
            "participants": names.get(row["id"], []),
        }
        for row in rows
    ]
