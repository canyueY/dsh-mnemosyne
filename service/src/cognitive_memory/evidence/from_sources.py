# -*- coding: utf-8 -*-
"""Materialize Evidence from existing Observation / memory rows.

Never invents body text, observation ids, timestamps, confidence, or Verified.
Does not assess evidence valid and does not verify Claims.
"""
from __future__ import annotations

import json
from typing import Any

from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.evidence.object_store import EvidenceObjectStore
from cognitive_memory.storage.db import Database


def _parse_ids(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x or "").strip()]
    if not raw:
        return []
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except json.JSONDecodeError:
        return []
    if isinstance(data, list):
        return [str(x).strip() for x in data if str(x or "").strip()]
    return []


def _nz(value: Any) -> str | None:
    text = str(value or "").strip()
    return text or None


def materialize_from_claim_sources(
    db: Database,
    *,
    confirm: bool,
    limit: int = 5000,
    after_id: str = "",
) -> dict[str, Any]:
    if not confirm:
        return {"ok": False, "detail": "confirm_required"}
    lim = max(1, min(int(limit or 5000), 5000))
    estore = EvidenceObjectStore(db)
    cstore = ClaimStore(db)
    with db.exclusive() as conn:
        sql = """
            SELECT c.id, c.source_memory_id, c.bank_id
              FROM claims c
             WHERE COALESCE(c.source_memory_id, '') != ''
               AND NOT EXISTS (
                     SELECT 1 FROM claim_evidence ce
                      WHERE ce.claim_id = c.id
                        AND ce.role IN ('support', 'supports')
                   )
        """
        args: list[Any] = []
        if after_id:
            sql += " AND c.id > ?"
            args.append(after_id)
        sql += " ORDER BY c.id LIMIT ?"
        args.append(lim)
        candidates = conn.execute(sql, tuple(args)).fetchall()

    created = 0
    deduped = 0
    attached = 0
    from_observation = 0
    from_memory = 0
    skipped_missing_memory = 0
    skipped_empty = 0
    errors: list[dict[str, str]] = []
    samples: list[dict[str, Any]] = []
    last = after_id

    for row in candidates:
        cid = str(row["id"])
        mid = str(row["source_memory_id"])
        bank = str(row["bank_id"] or "personal")
        last = cid
        with db.exclusive() as conn:
            mem = conn.execute(
                """
                SELECT id, content, source_ids_json, created_at, confidence,
                       type, metadata_json, bank_id
                  FROM memories WHERE id=?
                """,
                (mid,),
            ).fetchone()
            me_rows = conn.execute(
                "SELECT observation_id FROM memory_evidence WHERE memory_id=?",
                (mid,),
            ).fetchall()
        if mem is None:
            skipped_missing_memory += 1
            continue
        source_ids = _parse_ids(mem["source_ids_json"])
        for link in me_rows:
            oid = str(link["observation_id"] or "").strip()
            if oid and oid not in source_ids:
                source_ids.append(oid)
        obs = None
        for oid in source_ids:
            with db.exclusive() as conn:
                obs = conn.execute(
                    """
                    SELECT id, content, occurred_at, created_at, producer, source_kind
                      FROM observations WHERE id=?
                    """,
                    (oid,),
                ).fetchone()
            if obs is not None:
                break
        mem_content = str(mem["content"] or "")
        mem_bank = str(mem["bank_id"] or bank or "personal")
        weak = str(mem["type"] or "") in {"episodic", "working"}
        if obs is not None:
            recorded = _nz(obs["occurred_at"]) or _nz(obs["created_at"])
            content = str(obs["content"] or mem_content)
            if not content.strip():
                skipped_empty += 1
                continue
            pack = estore.create_from_observation(
                str(obs["id"]),
                bank_id=mem_bank,
                producer=str(obs["producer"] or ""),
                legacy_memory_id=mid,
                content=content,
                metadata={
                    "materialized_from": "observation",
                    "weak_signal": weak,
                    "recorded_at": recorded,
                    "valid_from": recorded,
                    "valid_to": None,
                    "confidence": mem["confidence"],
                    "source_kind": obs["source_kind"],
                    "inferred": False,
                },
                chain=[
                    {
                        "step": "observation",
                        "ref": str(obs["id"]),
                        "recorded_at": recorded,
                    }
                ],
            )
            source_kind = "observation"
        else:
            recorded = _nz(mem["created_at"])
            content = mem_content
            if not content.strip():
                skipped_empty += 1
                continue
            pack = estore.create(
                source_type="memory",
                source_ref=mid,
                bank_id=mem_bank,
                content_for_fingerprint=content,
                producer="",
                root_source_id=mid,
                role_hint="support",
                provenance_status="partial",
                chain=[{"step": "memory", "ref": mid, "recorded_at": recorded}],
                legacy_memory_id=mid,
                metadata={
                    "materialized_from": "memory",
                    "weak_signal": True,
                    "recorded_at": recorded,
                    "valid_from": recorded,
                    "valid_to": None,
                    "confidence": mem["confidence"],
                    "inferred": False,
                    "note": "no_observation_row_source_is_memory_text",
                },
            )
            source_kind = "memory"
        if not pack.get("ok") or not (pack.get("evidence") or {}).get("id"):
            errors.append(
                {
                    "claim_id": cid,
                    "detail": str(pack.get("detail") or "evidence_create_failed"),
                }
            )
            continue
        if pack.get("deduped"):
            deduped += 1
        else:
            created += 1
        if source_kind == "observation":
            from_observation += 1
        else:
            from_memory += 1
        eid = str(pack["evidence"]["id"])
        att = cstore.attach_evidence(cid, eid, role="support")
        if att.get("ok"):
            attached += 1
            if len(samples) < 8:
                samples.append(
                    {
                        "claim_id": cid,
                        "evidence_id": eid,
                        "source_type": source_kind,
                        "source_ref": pack["evidence"].get("source_ref"),
                        "validation_state": pack["evidence"].get("validation_state"),
                        "deduped": bool(pack.get("deduped")),
                    }
                )
        else:
            errors.append(
                {
                    "claim_id": cid,
                    "detail": str(att.get("detail") or "attach_failed"),
                }
            )

    return {
        "ok": True,
        "scanned": len(candidates),
        "created": created,
        "deduped": deduped,
        "attached": attached,
        "from_observation": from_observation,
        "from_memory": from_memory,
        "skipped_missing_memory": skipped_missing_memory,
        "skipped_empty": skipped_empty,
        "error_count": len(errors),
        "errors": errors[:20],
        "last_id": last,
        "samples": samples,
        "note": (
            "Evidence copied from existing Observation/memory only; "
            "validation_state stays unverified; Claims not auto-Verified"
        ),
    }
