# -*- coding: utf-8 -*-
"""One-time permit consumption. This ledger is not the migration audit log."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

STATES = {
    "ISSUED",
    "APPROVED",
    "EXECUTING",
    "COMMITTED",
    "FAILED",
    "COMMIT_UNKNOWN",
    "RECONCILED",
}


class PermitError(RuntimeError):
    def __init__(self, message: str, *, state: str | None = None) -> None:
        super().__init__(message)
        self.state = state


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class PermitLedger:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS permit_consumption (
              permit_id TEXT PRIMARY KEY,
              permit_sha256 TEXT NOT NULL,
              operation TEXT NOT NULL,
              state TEXT NOT NULL,
              updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
        conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def get(self, permit_id: str) -> dict | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT permit_id, permit_sha256, operation, state, updated_at FROM permit_consumption WHERE permit_id=?",
                (permit_id,),
            ).fetchone()
            return None if row is None else dict(row)
        finally:
            conn.close()

    def approve(self, permit_id: str, permit_sha256: str, operation: str) -> str:
        """Record APPROVED. The same digest may be seen twice. A different digest is rejected."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT state, permit_sha256 FROM permit_consumption WHERE permit_id=?",
                (permit_id,),
            ).fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO permit_consumption(permit_id, permit_sha256, operation, state, updated_at) VALUES (?, ?, ?, 'APPROVED', ?)",
                    (permit_id, permit_sha256, operation, _now()),
                )
                conn.commit()
                return "APPROVED"
            if row["permit_sha256"] != permit_sha256:
                conn.rollback()
                raise PermitError("permit_digest_conflict", state=row["state"])
            conn.commit()
            return str(row["state"])
        finally:
            conn.close()

    def claim(self, permit_id: str, permit_sha256: str) -> None:
        """Move APPROVED to EXECUTING exactly once."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            cursor = conn.execute(
                """
                UPDATE permit_consumption
                   SET state='EXECUTING', updated_at=?
                 WHERE permit_id=? AND permit_sha256=? AND state='APPROVED'
                """,
                (_now(), permit_id, permit_sha256),
            )
            if cursor.rowcount != 1:
                row = conn.execute(
                    "SELECT state FROM permit_consumption WHERE permit_id=?",
                    (permit_id,),
                ).fetchone()
                conn.rollback()
                state = None if row is None else str(row["state"])
                raise PermitError("permit_not_consumable", state=state)
            conn.commit()
        finally:
            conn.close()

    def transition(self, permit_id: str, state: str, *, expected: set[str]) -> None:
        if state not in STATES:
            raise PermitError("permit_state_unknown")
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            marks = ",".join("?" for _ in expected)
            cursor = conn.execute(
                f"""
                UPDATE permit_consumption
                   SET state=?, updated_at=?
                 WHERE permit_id=? AND state IN ({marks})
                """,
                (state, _now(), permit_id, *sorted(expected)),
            )
            if cursor.rowcount != 1:
                row = conn.execute(
                    "SELECT state FROM permit_consumption WHERE permit_id=?",
                    (permit_id,),
                ).fetchone()
                conn.rollback()
                raise PermitError(
                    "permit_transition_rejected",
                    state=None if row is None else str(row["state"]),
                )
            conn.commit()
        finally:
            conn.close()
