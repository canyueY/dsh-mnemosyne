# -*- coding: utf-8 -*-
"""Subprocess helpers for revision, grant, lock, and outbox races."""
from __future__ import annotations

import os
import sys

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_federation import flush_notifications, process_bank, publish_source, register_dependency
from cognitive_memory.identity import issue_grant, register_agent


def _refuse(db) -> None:
    path = str(db.path).lower()
    if "mnemosyne memory bank" in path or "production-backup" in path:
        raise SystemExit("refusing production path")


def _seed(db) -> None:
    now = "2026-11-14T00:00:00Z"
    with db.transaction() as conn:
        for bank in ("src", "bank-b"):
            conn.execute(
                "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES (?,?, '', '{}', ?, ?)",
                (bank, bank, now, now),
            )
        conn.execute(
            """
            INSERT INTO evidences(
              id, bank_id, source_type, source_ref, fingerprint, provenance_status,
              independence_key, root_source_id, producer, role_hint, validation_state,
              security_json, chain_json, metadata_json, created_at, updated_at
            ) VALUES ('evd','src','synthetic','','fp','partial','','','t','support',
                     'unverified','{}','[]','{}',?,?)
            """,
            (now, now),
        )
        conn.execute(
            """
            INSERT INTO claims(
              id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
              verification_status, scope_json, created_at, updated_at
            ) VALUES ('clm-b','bank-b','v1','{}','','h-clm-b','proposed','unverified','{}',?,?)
            """,
            (now, now),
        )
    register_agent(db, agent_id="svc:crash", display_name="crash", metadata={"principal_type": "service"})
    issue_grant(
        db, "svc:crash", permissions=["memory.read", "memory.write"],
        banks=["src", "bank-b"], expires_in_sec=600,
    )
    publish_source(
        db, source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
        revision=1, lifecycle="active", belief="available", event_sequence=1,
    )
    register_dependency(
        db, agent_id="svc:crash", consumer_bank_id="bank-b", consumer_instance_id="clm-b",
        source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
        dependency_group_id="g1", idempotency_key="hold-1",
    )


def main() -> None:
    mode = sys.argv[1]
    data_dir = sys.argv[2]
    ctx = build_context(data_dir=data_dir, token="node-token")
    db = ctx.db
    _refuse(db)
    if mode == "hold":
        os.environ["M2A73_HOLD"] = sys.argv[3]
        os.environ["M2A73_MARKER"] = os.path.join(data_dir, "marker.txt")
        os.environ["M2A73_RELEASE"] = os.path.join(data_dir, "release.txt")
        _seed(db)
        process_bank(db, "bank-b")
        return
    if mode == "publish":
        publish_source(
            db, source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
            revision=int(sys.argv[3]), lifecycle=sys.argv[4],
            belief="available" if sys.argv[4] == "active" else "unknown",
            event_sequence=int(sys.argv[3]),
        )
        return
    if mode == "flush":
        flush_notifications(db, "bank-b")
        return
    if mode == "process":
        process_bank(db, "bank-b")
        return
    raise SystemExit("unknown mode")


if __name__ == "__main__":
    main()
