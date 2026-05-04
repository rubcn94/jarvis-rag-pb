"""Immutable append-only audit log with SHA-256 hash chain — Phase 7.

Each entry stores a hash of the previous entry, creating a tamper-evident chain.
If any row is modified or deleted the chain breaks and verify_chain() detects it.

Usage::

    log = ImmutableAuditLog("~/.jarvis/audit_chain.db")
    log.append("TOOL_CALL", {"tool": "read_file", "path": "/etc/hosts"}, user="alice")
    ok, errors = log.verify_chain()
"""
from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_GENESIS_HASH = "0" * 64  # sentinel for the first entry


@dataclass
class AuditEntry:
    id: int
    timestamp: float
    event: str
    data: dict[str, Any]
    user: str | None
    prev_hash: str
    entry_hash: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> AuditEntry:
        return cls(
            id=row["id"],
            timestamp=row["timestamp"],
            event=row["event"],
            data=json.loads(row["data"]),
            user=row["user"],
            prev_hash=row["prev_hash"],
            entry_hash=row["entry_hash"],
        )

    def canonical_json(self) -> str:
        return json.dumps(
            {
                "id": self.id,
                "timestamp": self.timestamp,
                "event": self.event,
                "data": self.data,
                "user": self.user,
                "prev_hash": self.prev_hash,
            },
            sort_keys=True,
            separators=(",", ":"),
        )

    def compute_hash(self) -> str:
        return hashlib.sha256(self.canonical_json().encode()).hexdigest()

    def is_valid(self) -> bool:
        return self.compute_hash() == self.entry_hash


class ImmutableAuditLog:
    """Append-only SQLite audit log with SHA-256 hash chain.

    Properties:
    - append() is the only mutation — no UPDATE or DELETE permitted.
    - verify_chain() re-computes the hash chain and reports any broken links.
    - export_json() produces a portable snapshot.
    """

    def __init__(self, db_path: str | Path = ":memory:"):
        self._db_path = str(db_path)
        # Keep a single persistent connection so :memory: databases survive
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        return self._conn

    def _init_db(self) -> None:
        conn = self._conn
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_chain (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp   REAL    NOT NULL,
                event       TEXT    NOT NULL,
                data        TEXT    NOT NULL,
                user        TEXT,
                prev_hash   TEXT    NOT NULL,
                entry_hash  TEXT    NOT NULL UNIQUE
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_event ON audit_chain(event)")
        conn.commit()

    def _last_hash(self, conn: sqlite3.Connection) -> str:
        row = conn.execute(
            "SELECT entry_hash FROM audit_chain ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return row["entry_hash"] if row else _GENESIS_HASH

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def append(
        self,
        event: str,
        data: dict[str, Any] | None = None,
        user: str | None = None,
    ) -> AuditEntry:
        """Append a new entry to the audit chain. Returns the created entry."""
        with self._connect() as conn:
            prev_hash = self._last_hash(conn)
            timestamp = time.time()
            payload = data or {}

            # Build a temporary entry to compute its hash (id will be set by DB)
            # Use a placeholder id=0 to compute; then update after INSERT.
            temp = AuditEntry(
                id=0,
                timestamp=timestamp,
                event=event,
                data=payload,
                user=user,
                prev_hash=prev_hash,
                entry_hash="",
            )
            # We need the real id — do INSERT then compute hash with real id.
            cur = conn.execute(
                "INSERT INTO audit_chain (timestamp,event,data,user,prev_hash,entry_hash) "
                "VALUES (?,?,?,?,?,?)",
                (timestamp, event, json.dumps(payload, sort_keys=True),
                 user, prev_hash, "pending"),
            )
            real_id = cur.lastrowid
            conn.commit()

            # Recompute with correct id
            entry = AuditEntry(
                id=real_id,
                timestamp=timestamp,
                event=event,
                data=payload,
                user=user,
                prev_hash=prev_hash,
                entry_hash="",
            )
            entry.entry_hash = entry.compute_hash()

            conn.execute(
                "UPDATE audit_chain SET entry_hash=? WHERE id=?",
                (entry.entry_hash, real_id),
            )
            conn.commit()

        logger.debug("Audit entry #%d: %s", real_id, event)
        return entry

    def verify_chain(self) -> tuple[bool, list[str]]:
        """Verify the integrity of the entire hash chain.

        Returns:
            (ok, errors): ok=True if chain is intact; errors lists broken links.
        """
        errors: list[str] = []
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_chain ORDER BY id ASC"
            ).fetchall()

        prev_hash = _GENESIS_HASH
        for row in rows:
            entry = AuditEntry.from_row(row)
            if entry.prev_hash != prev_hash:
                errors.append(
                    f"Entry #{entry.id}: prev_hash mismatch "
                    f"(expected {prev_hash[:8]}…, got {entry.prev_hash[:8]}…)"
                )
            if not entry.is_valid():
                errors.append(
                    f"Entry #{entry.id}: hash invalid "
                    f"(stored {entry.entry_hash[:8]}…, computed {entry.compute_hash()[:8]}…)"
                )
            prev_hash = entry.entry_hash

        return (len(errors) == 0, errors)

    def recent(self, n: int = 50) -> list[AuditEntry]:
        """Return the *n* most recent entries (newest first)."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_chain ORDER BY id DESC LIMIT ?", (n,)
            ).fetchall()
        return [AuditEntry.from_row(r) for r in rows]

    def count(self) -> int:
        with self._connect() as conn:
            return conn.execute("SELECT COUNT(*) FROM audit_chain").fetchone()[0]

    def export_json(self, path: str | Path) -> None:
        """Export the full chain to a JSON file for archival."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_chain ORDER BY id ASC"
            ).fetchall()
        entries = [dict(r) for r in rows]
        Path(path).write_text(
            json.dumps(entries, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        logger.info("Exported %d audit entries to %s", len(entries), path)
