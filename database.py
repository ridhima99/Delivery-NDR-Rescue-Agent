
import sqlite3
import os
from pathlib import Path
from datetime import datetime, timezone

# Vercel allows temporary writes in /tmp.
# Local development continues to use dellivery.db.
if os.getenv("VERCEL"):
    DB_PATH = os.getenv("DB_PATH", "/tmp/dellivery.db")
else:
    DB_PATH = os.getenv(
        "DB_PATH",
        str(Path(__file__).resolve().parent / "dellivery.db")
    )


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            customer_name TEXT NOT NULL,
            phone TEXT NOT NULL UNIQUE,
            address TEXT NOT NULL,
            ndr_reason TEXT NOT NULL,
            status TEXT NOT NULL,
            requested_slot TEXT,
            pending_address TEXT,
            updated_at TEXT NOT NULL
        )""")

        conn.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone TEXT NOT NULL,
            role TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""")

        conn.execute("""CREATE TABLE IF NOT EXISTS processed_webhooks (
            message_id TEXT PRIMARY KEY,
            processed_at TEXT NOT NULL
        )""")


def create_demo_order(reset=False):
    with connect() as conn:
        if reset:
            conn.execute("DELETE FROM orders WHERE order_id='DL101'")
            conn.execute(
                "DELETE FROM messages WHERE phone='919876543210'"
            )

        conn.execute("""INSERT OR IGNORE INTO orders
            (order_id, customer_name, phone, address,
             ndr_reason, status, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                "DL101",
                "Rahul",
                "919876543210",
                "Andheri East, Mumbai",
                "Customer unavailable",
                "NDR",
                datetime.now(timezone.utc).isoformat()
            )
        )


def rowdict(row):
    return dict(row) if row else None


def get_order(order_id=None, phone=None):
    with connect() as conn:
        if order_id:
            row = conn.execute(
                "SELECT * FROM orders WHERE order_id=?",
                (order_id,)
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM orders WHERE phone=?",
                (phone,)
            ).fetchone()

        return rowdict(row)


def list_orders():
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM orders ORDER BY updated_at DESC"
        ).fetchall()
        return [dict(row) for row in rows]


def save_message(phone, role, message):
    with connect() as conn:
        conn.execute(
            """INSERT INTO messages
            (phone, role, message, created_at)
            VALUES (?, ?, ?, ?)""",
            (
                phone,
                role,
                message,
                datetime.now(timezone.utc).isoformat()
            )
        )


def get_history(phone, limit=12):
    with connect() as conn:
        rows = conn.execute(
            """SELECT role, message FROM messages
            WHERE phone=? ORDER BY id DESC LIMIT ?""",
            (phone, limit)
        ).fetchall()

        return [dict(row) for row in reversed(rows)]


def update_order(order_id, status, slot=None, address=None):
    with connect() as conn:
        conn.execute(
            """UPDATE orders
            SET status=?,
                requested_slot=COALESCE(?, requested_slot),
                pending_address=COALESCE(?, pending_address),
                updated_at=?
            WHERE order_id=?""",
            (
                status,
                slot,
                address,
                datetime.now(timezone.utc).isoformat(),
                order_id
            )
        )


def message_seen(message_id):
    with connect() as conn:
        return conn.execute(
            "SELECT 1 FROM processed_webhooks WHERE message_id=?",
            (message_id,)
        ).fetchone() is not None


def mark_message_seen(message_id):
    with connect() as conn:
        conn.execute(
            """INSERT OR IGNORE INTO processed_webhooks
            (message_id, processed_at) VALUES (?, ?)""",
            (
                message_id,
                datetime.now(timezone.utc).isoformat()
            )
        )
