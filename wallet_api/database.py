"""SQLite connection, schema, transaction, and idempotency helpers."""

import json
import sqlite3
from contextlib import contextmanager
from typing import Iterator

from fastapi import HTTPException


def connect(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=30)
    db.row_factory = sqlite3.Row
    return db


def initialize_database(path: str) -> None:
    with connect(path) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                balance_paise INTEGER NOT NULL DEFAULT 0 CHECK (balance_paise >= 0)
            );
            CREATE TABLE IF NOT EXISTS idempotency (
                key TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                response TEXT NOT NULL
            );
            """
        )


@contextmanager
def transaction(path: str) -> Iterator[sqlite3.Connection]:
    db = connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def require_account(db: sqlite3.Connection, account_id: int) -> sqlite3.Row:
    row = db.execute(
        "SELECT id, balance_paise FROM accounts WHERE id=?", (account_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Account {account_id} not found")
    return row


def replay(db: sqlite3.Connection, key: str | None, payload: dict) -> dict | None:
    if key is None:
        return None
    if not key.strip():
        raise HTTPException(status_code=400, detail="Idempotency-Key cannot be empty")
    row = db.execute(
        "SELECT payload, response FROM idempotency WHERE key=?", (key,)
    ).fetchone()
    if row is None:
        return None
    if row["payload"] != json.dumps(payload, sort_keys=True):
        raise HTTPException(
            status_code=409,
            detail="Idempotency-Key was already used with a different request",
        )
    return json.loads(row["response"])


def save_replay(
    db: sqlite3.Connection, key: str | None, payload: dict, response: dict
) -> None:
    if key is not None:
        db.execute(
            "INSERT INTO idempotency(key, payload, response) VALUES (?, ?, ?)",
            (key, json.dumps(payload, sort_keys=True), json.dumps(response, sort_keys=True)),
        )
