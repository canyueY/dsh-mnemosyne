# -*- coding: utf-8 -*-
"""Append-only checkpoint files. This directory is not the Mnemosyne database."""
from __future__ import annotations

import json
from pathlib import Path

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_authority_protocol import (
    GENESIS,
    PROTOCOL,
    AuthorityLog,
    canonical,
)


class CheckpointStore:
    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "checkpoints.jsonl"
        self.side_path = self.directory / "forks.jsonl"

    def entries(self) -> list[dict]:
        if not self.path.is_file():
            return []
        rows = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
        return rows

    def forks(self) -> list[dict]:
        if not self.side_path.is_file():
            return []
        return [json.loads(line) for line in self.side_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def head(self) -> dict | None:
        rows = self.entries()
        if not rows:
            return None
        return rows[-1]["checkpoint"]

    def append(self, entry: dict) -> None:
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True, separators=(",", ":")) + "\n")

    def remember_fork(self, entry: dict) -> None:
        with self.side_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True, separators=(",", ":")) + "\n")

    def export_history(self, authority_id: str, trust_domain_id: str) -> bytes:
        payload = {
            "protocol": PROTOCOL,
            "authority_id": authority_id,
            "trust_domain_id": trust_domain_id,
            "entries": self.entries(),
        }
        return canonical(payload)

    def verify(self, public) -> dict:
        if not self.entries() and not self.forks():
            return {"head": None, "count": 0, "authority_id": None}
        verified = AuthorityLog.verify_history(self.export_history(self.entries()[0]["checkpoint"]["authority_id"], self.entries()[0]["checkpoint"]["trust_domain_id"]), public)
        if self.head()["previous_state_digest"] != GENESIS and verified["count"] != len(self.entries()):
            raise IsolatedMigrationError("authority_rejected", committed=False)
        return verified

    def import_history(self, raw: bytes, public) -> dict:
        """Replace this empty store with a verified history. Do not invent a new authority."""
        if self.entries():
            raise IsolatedMigrationError("store_not_empty", committed=False)
        verified = AuthorityLog.verify_history(raw, public)
        payload = json.loads(raw.decode("utf-8"))
        for entry in payload["entries"]:
            self.append(entry)
        return verified
