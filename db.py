"""SQLite layer for Smart Budget Manager."""
import hashlib
import sqlite3
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).parent / "data" / "budget.db"


def get_conn():
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,              -- YYYY-MM-DD
                amount REAL NOT NULL,            -- always positive
                type TEXT NOT NULL CHECK (type IN ('expense','income')),
                description TEXT,
                category TEXT,
                source TEXT DEFAULT 'manual',
                hash TEXT UNIQUE                 -- for duplicate detection
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS budgets (
                category TEXT PRIMARY KEY,       -- 'TOTAL' = overall monthly limit
                monthly_limit REAL NOT NULL
            )"""
        )


def make_hash(date, amount, description, ref=""):
    raw = f"{date}|{round(float(amount), 2)}|{(description or '').strip().lower()}|{ref}"
    return hashlib.sha256(raw.encode()).hexdigest()


def add_transaction(date, amount, type_, description, category, source="manual", ref=""):
    """Returns True if inserted, False if it was a duplicate."""
    h = make_hash(date, amount, description, ref)
    try:
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO transactions (date, amount, type, description, category, source, hash) "
                "VALUES (?,?,?,?,?,?,?)",
                (str(date), float(amount), type_, description, category, source, h),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def get_transactions(start=None, end=None, category=None, type_=None, search=None):
    q, params = "SELECT * FROM transactions WHERE 1=1", []
    if start:
        q += " AND date >= ?"; params.append(str(start))
    if end:
        q += " AND date <= ?"; params.append(str(end))
    if category and category != "All":
        q += " AND category = ?"; params.append(category)
    if type_ and type_ != "All":
        q += " AND type = ?"; params.append(type_)
    if search:
        q += " AND description LIKE ?"; params.append(f"%{search}%")
    q += " ORDER BY date DESC, id DESC"
    with get_conn() as conn:
        return pd.read_sql_query(q, conn, params=params)


def update_category(txn_id, category):
    with get_conn() as conn:
        conn.execute("UPDATE transactions SET category=? WHERE id=?", (category, txn_id))


def delete_transaction(txn_id):
    with get_conn() as conn:
        conn.execute("DELETE FROM transactions WHERE id=?", (txn_id,))


def set_budget(category, limit):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO budgets (category, monthly_limit) VALUES (?,?) "
            "ON CONFLICT(category) DO UPDATE SET monthly_limit=excluded.monthly_limit",
            (category, float(limit)),
        )


def get_budgets():
    with get_conn() as conn:
        return pd.read_sql_query("SELECT * FROM budgets", conn)


def exists_from_other_source(date, amount, type_, description, source):
    """True if the same transaction was already stored from a different source (e.g. bank statement vs SMS)."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM transactions WHERE date=? AND amount=? AND type=? AND description=? AND source<>? LIMIT 1",
            (str(date), float(amount), type_, description, source),
        ).fetchone()
    return row is not None