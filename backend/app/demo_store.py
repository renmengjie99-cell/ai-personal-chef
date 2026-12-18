"""Simple SQLite history store used by demo mode."""
from __future__ import annotations

import sqlite3
import time

from . import config


def _db_path():
    return config.DB_DIR / "demo_history.db"


def _conn() -> sqlite3.Connection:
    config.DB_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(_db_path()))
    con.execute(
        """CREATE TABLE IF NOT EXISTS demo_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            thread_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            ts REAL NOT NULL
        )"""
    )
    con.commit()
    return con


def add(thread_id: str, role: str, content: str) -> None:
    con = _conn()
    try:
        with con:
            con.execute(
                "INSERT INTO demo_messages(thread_id, role, content, ts) VALUES (?,?,?,?)",
                (thread_id, role, content, time.time()),
            )
    finally:
        con.close()


def get(thread_id: str) -> list[dict[str, str]]:
    con = _conn()
    try:
        rows = con.execute(
            "SELECT role, content FROM demo_messages WHERE thread_id=? ORDER BY id",
            (thread_id,),
        ).fetchall()
    finally:
        con.close()
    return [{"role": role, "content": content} for role, content in rows]


def clear(thread_id: str) -> None:
    con = _conn()
    try:
        with con:
            con.execute("DELETE FROM demo_messages WHERE thread_id=?", (thread_id,))
    finally:
        con.close()
