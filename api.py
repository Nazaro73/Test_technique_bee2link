"""Flask API exposing POST /end-of-call to persist call summaries."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request

DB_PATH = Path(__file__).parent / "calls.db"


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS calls (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                room_name       TEXT,
                appointment_date TEXT,
                ended_at        TEXT NOT NULL
            )
            """
        )


app = Flask(__name__)
init_db()


@app.post("/end-of-call")
def end_of_call():
    payload = request.get_json(silent=True) or {}

    room_name = payload.get("room_name")
    appointment_date = payload.get("appointment_date")
    ended_at = payload.get("ended_at") or datetime.now(timezone.utc).isoformat()

    with get_db() as conn:
        cursor = conn.execute(
            "INSERT INTO calls (room_name, appointment_date, ended_at) VALUES (?, ?, ?)",
            (room_name, appointment_date, ended_at),
        )
        call_id = cursor.lastrowid

    return jsonify({"id": call_id, "status": "ok"}), 201


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
