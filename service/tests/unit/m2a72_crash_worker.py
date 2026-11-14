# -*- coding: utf-8 -*-
"""Subprocess used by the OS-kill recovery test. It sleeps at a crash point."""
from __future__ import annotations

import os
import sys
import time

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

os.environ["M2A72_OS_KILL"] = "1"

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_federation import process_bank, publish_source, register_dependency
from cognitive_memory.identity import issue_grant, register_agent


def main() -> None:
    stage = sys.argv[1]
    data_dir = sys.argv[2]
    os.environ["M2A72_MARKER"] = os.path.join(data_dir, "marker.txt")
    ctx = build_context(data_dir=data_dir, token="node-token")
    db = ctx.db
    path = str(db.path).lower()
    if "mnemosyne memory bank" in path or "production-backup" in path:
        raise SystemExit("refusing production path")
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
        dependency_group_id="g1", idempotency_key="crash-1",
    )
    if stage == "idle":
        from pathlib import Path
        Path(os.environ["M2A72_MARKER"]).write_text("idle", encoding="utf-8")
        time.sleep(120)
        return
    process_bank(db, "bank-b", crash_at=stage)


if __name__ == "__main__":
    main()
