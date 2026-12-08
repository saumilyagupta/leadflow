"""SQLite-backed CRM repository.

Idempotency and de-duplication are guaranteed by database constraints (primary keys on
webhook idempotency keys and on (kind, value) contact identities, UNIQUE(lead_id, template)
on the outbox), not only by application checks, so concurrent webhook replays are safe.
The interface is small on purpose so a Supabase/Postgres implementation can replace it.
"""
import json
import os
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

from pydantic import BaseModel

from leadflow.masking import mask_obj, mask_text
from leadflow.models import Contact, LeadStatus, NormalizedLead

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    channel TEXT NOT NULL,
    name TEXT, email TEXT, phone TEXT, ig_handle TEXT, ig_user_id TEXT,
    company TEXT,
    extraction_json TEXT,
    band TEXT, points INTEGER, confidence REAL, reason TEXT, signals_json TEXT,
    status TEXT NOT NULL,
    owner TEXT,
    clarifications_used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lead_identities (
    kind TEXT NOT NULL, value TEXT NOT NULL, lead_id TEXT NOT NULL REFERENCES leads(id),
    PRIMARY KEY (kind, value)
);
CREATE TABLE IF NOT EXISTS lead_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id TEXT NOT NULL REFERENCES leads(id),
    channel TEXT NOT NULL, text TEXT NOT NULL, received_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS webhook_events (
    idempotency_key TEXT PRIMARY KEY,
    lead_id TEXT,
    received_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id TEXT NOT NULL, kind TEXT NOT NULL, detail_json TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id TEXT, stage TEXT NOT NULL, model TEXT, prompt_version TEXT,
    input_masked TEXT, output_json TEXT, decision TEXT, action TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id TEXT NOT NULL, template TEXT NOT NULL, channel TEXT NOT NULL, body TEXT NOT NULL,
    status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT,
    created_at TEXT NOT NULL, sent_at TEXT,
    UNIQUE (lead_id, template)
);
CREATE TABLE IF NOT EXISTS extraction_cache (
    cache_key TEXT PRIMARY KEY,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS error_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id TEXT, stage TEXT NOT NULL, error TEXT NOT NULL, context_masked TEXT,
    resolved INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
);
"""

IDENTITY_FIELDS = ("email", "phone", "ig_user_id", "ig_handle")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class LeadRecord(BaseModel):
    id: str
    source: str
    channel: str
    contact: Contact
    company: Optional[str] = None
    extraction: Optional[Dict[str, Any]] = None
    band: Optional[str] = None
    points: Optional[int] = None
    confidence: Optional[float] = None
    reason: Optional[str] = None
    signals: Optional[Dict[str, int]] = None
    status: LeadStatus
    owner: Optional[str] = None
    clarifications_used: int = 0
    created_at: str
    updated_at: str


def identities_of(contact: Contact) -> List[Tuple[str, str]]:
    return [(f, getattr(contact, f)) for f in IDENTITY_FIELDS if getattr(contact, f)]


class Repository:
    def __init__(self, db_path: str = ":memory:"):
        if db_path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self._conn.executescript(SCHEMA)

    # -- low level -----------------------------------------------------------------
    def _execute(self, sql: str, params: Iterable[Any] = ()) -> sqlite3.Cursor:
        with self._lock:
            return self._conn.execute(sql, tuple(params))

    def _query(self, sql: str, params: Iterable[Any] = ()) -> List[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, tuple(params)).fetchall()

    # -- idempotency ---------------------------------------------------------------
    def claim_event(self, idempotency_key: str) -> bool:
        """Atomically claim a webhook event. False means it was already processed."""
        cur = self._execute(
            "INSERT OR IGNORE INTO webhook_events (idempotency_key, received_at) VALUES (?, ?)",
            (idempotency_key, now_iso()),
        )
        return cur.rowcount == 1

    def bind_event(self, idempotency_key: str, lead_id: str) -> None:
        self._execute(
            "UPDATE webhook_events SET lead_id = ? WHERE idempotency_key = ?",
            (lead_id, idempotency_key),
        )

    def event_lead_id(self, idempotency_key: str) -> Optional[str]:
        rows = self._query(
            "SELECT lead_id FROM webhook_events WHERE idempotency_key = ?", (idempotency_key,)
        )
        return rows[0]["lead_id"] if rows else None

    def release_event(self, idempotency_key: str) -> None:
        """Un-claim an event whose processing failed before anything was stored."""
        self._execute("DELETE FROM webhook_events WHERE idempotency_key = ?", (idempotency_key,))

    # -- leads & de-duplication ----------------------------------------------------
    def find_lead_by_identities(self, contact: Contact) -> Optional[str]:
        ids = identities_of(contact)
        if not ids:
            return None
        clause = " OR ".join(["(kind = ? AND value = ?)"] * len(ids))
        params = [part for pair in ids for part in pair]
        rows = self._query(
            "SELECT i.lead_id FROM lead_identities i JOIN leads l ON l.id = i.lead_id "
            "WHERE " + clause + " ORDER BY l.created_at LIMIT 1",
            params,
        )
        return rows[0]["lead_id"] if rows else None

    def resolve_lead(self, lead: NormalizedLead) -> Tuple[str, bool]:
        """Return (lead_id, created). Same person across channels -> same lead."""
        with self._lock:
            existing = self.find_lead_by_identities(lead.contact)
            if existing:
                self._merge_contact(existing, lead)
                return existing, False
            lead_id = "lead_" + uuid.uuid4().hex[:12]
            ts = now_iso()
            c = lead.contact
            self._execute(
                "INSERT INTO leads (id, source, channel, name, email, phone, ig_handle, ig_user_id,"
                " company, status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (lead_id, lead.source.value, lead.channel.value, c.name, c.email, c.phone,
                 c.ig_handle, c.ig_user_id, lead.company, LeadStatus.NEW.value, ts, ts),
            )
            self._attach_identities(lead_id, lead.contact)
            return lead_id, True

    def _attach_identities(self, lead_id: str, contact: Contact) -> None:
        for kind, value in identities_of(contact):
            self._execute(
                "INSERT OR IGNORE INTO lead_identities (kind, value, lead_id) VALUES (?, ?, ?)",
                (kind, value, lead_id),
            )

    def _merge_contact(self, lead_id: str, lead: NormalizedLead) -> None:
        c = lead.contact
        self._execute(
            "UPDATE leads SET name = COALESCE(name, ?), email = COALESCE(email, ?),"
            " phone = COALESCE(phone, ?), ig_handle = COALESCE(ig_handle, ?),"
            " ig_user_id = COALESCE(ig_user_id, ?), company = COALESCE(company, ?),"
            " updated_at = ? WHERE id = ?",
            (c.name, c.email, c.phone, c.ig_handle, c.ig_user_id, lead.company, now_iso(), lead_id),
        )
        self._attach_identities(lead_id, c)

    def get_lead(self, lead_id: str) -> Optional[LeadRecord]:
        rows = self._query("SELECT * FROM leads WHERE id = ?", (lead_id,))
        if not rows:
            return None
        r = rows[0]
        return LeadRecord(
            id=r["id"], source=r["source"], channel=r["channel"],
            contact=Contact(name=r["name"], email=r["email"], phone=r["phone"],
                            ig_handle=r["ig_handle"], ig_user_id=r["ig_user_id"]),
            company=r["company"],
            extraction=json.loads(r["extraction_json"]) if r["extraction_json"] else None,
            band=r["band"], points=r["points"], confidence=r["confidence"], reason=r["reason"],
            signals=json.loads(r["signals_json"]) if r["signals_json"] else None,
            status=LeadStatus(r["status"]), owner=r["owner"],
            clarifications_used=r["clarifications_used"],
            created_at=r["created_at"], updated_at=r["updated_at"],
        )

    def list_leads(self, status: Optional[LeadStatus] = None) -> List[LeadRecord]:
        if status:
            rows = self._query("SELECT id FROM leads WHERE status = ? ORDER BY created_at", (status.value,))
        else:
            rows = self._query("SELECT id FROM leads ORDER BY created_at")
        return [self.get_lead(r["id"]) for r in rows]

    def set_status(self, lead_id: str, status: LeadStatus, owner: Optional[str] = None) -> None:
        self._execute(
            "UPDATE leads SET status = ?, owner = COALESCE(?, owner), updated_at = ? WHERE id = ?",
            (status.value, owner, now_iso(), lead_id),
        )

    def save_qualification(self, lead_id: str, extraction: dict, band: str, points: int,
                           confidence: float, reason: str, signals: dict,
                           company: Optional[str] = None) -> None:
        """Persist the scored extraction. A company already on the lead (e.g. typed into the form) wins."""
        self._execute(
            "UPDATE leads SET extraction_json = ?, band = ?, points = ?, confidence = ?, reason = ?,"
            " signals_json = ?, company = COALESCE(NULLIF(company, ''), ?), updated_at = ? WHERE id = ?",
            (json.dumps(extraction), band, points, confidence, reason, json.dumps(signals),
             company or None, now_iso(), lead_id),
        )

    # -- extraction cache ----------------------------------------------------------
    def cached_extraction(self, cache_key: str) -> Optional[str]:
        rows = self._query("SELECT result_json FROM extraction_cache WHERE cache_key = ?", (cache_key,))
        return rows[0]["result_json"] if rows else None

    def cache_extraction(self, cache_key: str, result_json: str) -> None:
        self._execute(
            "INSERT OR IGNORE INTO extraction_cache (cache_key, result_json, created_at) VALUES (?,?,?)",
            (cache_key, result_json, now_iso()),
        )

    def increment_clarifications(self, lead_id: str) -> None:
        self._execute(
            "UPDATE leads SET clarifications_used = clarifications_used + 1 WHERE id = ?", (lead_id,)
        )

    # -- messages, activity, audit, errors -----------------------------------------
    def add_message(self, lead_id: str, channel: str, text: str, received_at: str) -> None:
        self._execute(
            "INSERT INTO lead_messages (lead_id, channel, text, received_at) VALUES (?,?,?,?)",
            (lead_id, channel, text, received_at),
        )

    def messages(self, lead_id: str) -> List[str]:
        rows = self._query("SELECT text FROM lead_messages WHERE lead_id = ? ORDER BY id", (lead_id,))
        return [r["text"] for r in rows]

    def add_activity(self, lead_id: str, kind: str, detail: Optional[dict] = None) -> None:
        self._execute(
            "INSERT INTO activities (lead_id, kind, detail_json, created_at) VALUES (?,?,?,?)",
            (lead_id, kind, json.dumps(mask_obj(detail or {})), now_iso()),
        )

    def activities(self, lead_id: str) -> List[Dict[str, Any]]:
        rows = self._query(
            "SELECT kind, detail_json, created_at FROM activities WHERE lead_id = ? ORDER BY id", (lead_id,)
        )
        return [{"kind": r["kind"], "detail": json.loads(r["detail_json"]), "at": r["created_at"]} for r in rows]

    def audit(self, lead_id: Optional[str], stage: str, model: Optional[str] = None,
              prompt_version: Optional[str] = None, input_text: Optional[str] = None,
              output: Any = None, decision: Optional[str] = None, action: Optional[str] = None) -> None:
        self._execute(
            "INSERT INTO audit_log (lead_id, stage, model, prompt_version, input_masked, output_json,"
            " decision, action, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (lead_id, stage, model, prompt_version, mask_text(input_text) if input_text else None,
             json.dumps(mask_obj(output)) if output is not None else None, decision, action, now_iso()),
        )

    def audit_rows(self, lead_id: str) -> List[Dict[str, Any]]:
        rows = self._query("SELECT * FROM audit_log WHERE lead_id = ? ORDER BY id", (lead_id,))
        return [dict(r) for r in rows]

    def enqueue_error(self, lead_id: Optional[str], stage: str, error: str, context: Any = None) -> None:
        self._execute(
            "INSERT INTO error_queue (lead_id, stage, error, context_masked, created_at) VALUES (?,?,?,?,?)",
            (lead_id, stage, error[:1000], json.dumps(mask_obj(context)) if context else None, now_iso()),
        )

    def errors(self, unresolved_only: bool = True) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM error_queue" + (" WHERE resolved = 0" if unresolved_only else "") + " ORDER BY id"
        return [dict(r) for r in self._query(sql)]

    # -- outbox --------------------------------------------------------------------
    def sent_templates(self, lead_id: str) -> List[str]:
        rows = self._query(
            "SELECT template FROM outbox WHERE lead_id = ? AND status IN ('pending', 'sent', 'failed')",
            (lead_id,),
        )
        return [r["template"] for r in rows]

    def enqueue_message(self, lead_id: str, template: str, channel: str, body: str) -> Optional[int]:
        """Insert a pending message; None if this template was already queued for the lead."""
        cur = self._execute(
            "INSERT OR IGNORE INTO outbox (lead_id, template, channel, body, status, created_at)"
            " VALUES (?,?,?,?, 'pending', ?)",
            (lead_id, template, channel, body, now_iso()),
        )
        return cur.lastrowid if cur.rowcount == 1 else None

    def mark_message(self, message_id: int, status: str, error: Optional[str] = None) -> None:
        self._execute(
            "UPDATE outbox SET status = ?, attempts = attempts + 1, last_error = ?,"
            " sent_at = CASE WHEN ? = 'sent' THEN ? ELSE sent_at END WHERE id = ?",
            (status, error, status, now_iso(), message_id),
        )

    def outbox(self, lead_id: Optional[str] = None, status: Optional[str] = None) -> List[Dict[str, Any]]:
        sql, params = "SELECT * FROM outbox WHERE 1=1", []
        if lead_id:
            sql, params = sql + " AND lead_id = ?", params + [lead_id]
        if status:
            sql, params = sql + " AND status = ?", params + [status]
        return [dict(r) for r in self._query(sql + " ORDER BY id", params)]
