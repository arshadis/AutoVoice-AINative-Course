import os
import json
import sqlite3
import uuid

from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo
from schemas import CarPreference


DB_PATH = os.getenv("HW3_DB", "hw3.db")
TIMEZONE = ZoneInfo("Asia/Tehran")


def now():
    return datetime.now(TIMEZONE).isoformat()


@contextmanager
def connection():
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")

    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db():
    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone TEXT UNIQUE NOT NULL,
            status TEXT NOT NULL DEFAULT 'eligible'
                CHECK(status IN (
                    'eligible', 'answered', 'opt-out'
                ))
        );

        CREATE TABLE IF NOT EXISTS calls (
            call_id TEXT PRIMARY KEY,
            phone TEXT NOT NULL,
            call_day TEXT NOT NULL,
            started_at TEXT NOT NULL,
            ended_at TEXT,
            prompt_version TEXT NOT NULL,
            transcript TEXT,
            extracted_intent TEXT,
            gate_result TEXT,
            reason TEXT,

            UNIQUE(phone, call_day),
            FOREIGN KEY(phone) REFERENCES contacts(phone)
        );

        CREATE TABLE IF NOT EXISTS preferences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            call_id TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            prompt_version TEXT NOT NULL,
            intent TEXT NOT NULL,
            make TEXT,
            model TEXT,
            body_type TEXT,
            budget TEXT,
            complete INTEGER NOT NULL,
            created_at TEXT NOT NULL,

            FOREIGN KEY(call_id) REFERENCES calls(call_id)
        );
        """)


def add_contact(phone):
    if not phone or not phone.strip():
        raise ValueError("Missing phone number")

    with connection() as db:
        db.execute(
            "INSERT OR IGNORE INTO contacts(phone) VALUES (?)",
            (phone.strip(),)
        )


def get_eligible_contacts():
    with connection() as db:
        rows = db.execute("""
            SELECT * FROM contacts
            WHERE status = 'eligible'
            ORDER BY id
        """).fetchall()

        return [dict(row) for row in rows]


def start_call(phone, prompt_version="v3"):
    if not phone or not phone.strip():
        raise ValueError("Missing phone number")

    call_id = str(uuid.uuid4())
    call_day = datetime.now(TIMEZONE).date().isoformat()

    with connection() as db:
        db.execute("BEGIN IMMEDIATE")

        contact = db.execute(
            "SELECT * FROM contacts WHERE phone = ?",
            (phone,)
        ).fetchone()

        if contact is None:
            raise ValueError("Number is not on the list")

        if contact["status"] != "eligible":
            raise ValueError("Number is not eligible")

        existing = db.execute("""
            SELECT call_id FROM calls
            WHERE phone = ? AND call_day = ?
        """, (phone, call_day)).fetchone()

        if existing:
            raise ValueError("Already called today")

        db.execute("""
            INSERT INTO calls (
                call_id, phone, call_day,
                started_at, prompt_version
            ) VALUES (?, ?, ?, ?, ?)
        """, (
            call_id,
            phone,
            call_day,
            now(),
            prompt_version
        ))

    return call_id


def finish_call(
    call_id,
    transcript,
    preference: CarPreference,
    blocked_reason=None
):
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")

        call = db.execute("""
            SELECT * FROM calls WHERE call_id = ?
        """, (call_id,)).fetchone()

        if call is None:
            raise ValueError("Unknown call ID")

        if call["ended_at"] is not None:
            raise ValueError("Call already finished")

        phone = call["phone"]

        contact = db.execute("""
            SELECT * FROM contacts WHERE phone = ?
        """, (phone,)).fetchone()

        result = "BLOCK"
        reason = "Incomplete or unclear preference"

        if preference.phone != phone:
            reason = "Phone mismatch"

        elif preference.intent == "opt-out":
            result = "OPT_OUT"
            reason = "Customer requested no future calls"

            db.execute("""
                UPDATE contacts
                SET status = 'opt-out'
                WHERE phone = ?
            """, (phone,))

        elif contact["status"] != "eligible":
            reason = "Contact is no longer eligible"

        elif blocked_reason:
            reason = blocked_reason

        elif (
            preference.intent == "prefer"
            and preference.complete
            and (
                (preference.model or "").strip()
                or (preference.body_type or "").strip()
            )
        ):
            db.execute("""
                INSERT INTO preferences (
                    call_id, phone, prompt_version,
                    intent, make, model, body_type,
                    budget, complete, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                call_id,
                phone,
                call["prompt_version"],
                preference.intent,
                preference.make,
                preference.model,
                preference.body_type,
                preference.budget,
                int(preference.complete),
                now()
            ))

            result = "PASS"
            reason = "Preference saved"

        db.execute("""
            UPDATE calls
            SET ended_at = ?,
                transcript = ?,
                extracted_intent = ?,
                gate_result = ?,
                reason = ?
            WHERE call_id = ?
        """, (
            now(),
            json.dumps(transcript, ensure_ascii=False),
            preference.model_dump_json(),
            result,
            reason,
            call_id
        ))

        db.execute("""
            UPDATE contacts
            SET status = 'answered'
            WHERE phone = ? AND status = 'eligible'
        """, (phone,))

        row = db.execute("""
            SELECT * FROM preferences WHERE call_id = ?
        """, (call_id,)).fetchone()

        return {
            "gate_result": result,
            "reason": reason,
            "row": dict(row) if row else None
        }


def get_calls():
    with connection() as db:
        rows = db.execute("""
            SELECT * FROM calls
            ORDER BY started_at DESC
        """).fetchall()

        return [dict(row) for row in rows]


def get_preferences():
    with connection() as db:
        rows = db.execute("""
            SELECT * FROM preferences
            ORDER BY id DESC
        """).fetchall()

        return [dict(row) for row in rows]
