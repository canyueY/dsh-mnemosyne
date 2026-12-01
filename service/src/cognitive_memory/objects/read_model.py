# -*- coding: utf-8 -*-
"""Authorized CognitiveObject queries. Server-side SecurityContext; no existence leak."""

from __future__ import annotations

from typing import Any

from cognitive_memory.governance.access import AccessContext
from cognitive_memory.objects.envelope import (
    from_claim_row,
    from_evidence_row,
    from_knowledge_row,
    from_memory_row,
    from_observation_row,
    kind_from_id,
    relation_envelope,
)
from cognitive_memory.storage.db import Database

NEIGHBORHOOD_CAP = 40
LIST_CAP = 50


def _object_citation(*, src: str, dst: str, ctype: str, source: str, note: str) -> dict[str, Any]:
    return {
        "relation_id": None,
        "from": src,
        "to": dst,
        "relation_type": ctype,
        "canonical_type": ctype,
        "direction": "forward",
        "polarity": "unknown",
        "confidence": None,
        "valid_from": None,
        "valid_to": None,
        "evidence_ids": [],
        "source_refs": [src],
        "audit_ref": None,
        "scope": "unknown",
        "status": "candidate",
        "version": 1,
        "deleted_at": None,
        "metadata": {"source": source},
        "note": note,
        "created_at": None,
    }


class ObjectUnavailable(Exception):
    """Same response for missing and unauthorized."""


def _disclosure(access: AccessContext, **extra: Any) -> dict[str, Any]:
    channel = "node_admin_diagnostic" if access.is_node_admin else "agent_grant"
    pack = {
        "channel": channel,
        "actor_kind": access.kind,
        "actor_id": access.actor_id if access.is_node_admin else access.actor_id,
        "truncated": False,
        "reason": None,
    }
    pack.update(extra)
    return pack


def _banks(access: AccessContext) -> list[str] | None:
    if access.is_node_admin:
        return None
    return list(access.banks or [])


def _ok_bank(access: AccessContext, bank_id: str | None) -> bool:
    allowed = _banks(access)
    if allowed is None:
        return True
    if not allowed:
        return False
    if not bank_id:
        return False
    return bank_id in allowed


class CognitiveObjectStore:
    def __init__(self, db: Database) -> None:
        self.db = db

    def _row(self, sql: str, params: tuple = ()) -> dict[str, Any] | None:
        with self.db.transaction() as conn:
            hit = conn.execute(sql, params).fetchone()
        return dict(hit) if hit else None

    def _rows(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        with self.db.transaction() as conn:
            hits = conn.execute(sql, params).fetchall()
        return [dict(x) for x in hits]

    def _count(self, sql: str, params: tuple = ()) -> int:
        with self.db.transaction() as conn:
            hit = conn.execute(sql, params).fetchone()
        return int(hit[0] if hit else 0)

    def aggregates(self, access: AccessContext) -> dict[str, Any]:
        allowed = _banks(access)
        def cnt(table: str, bank_col: str | None = "bank_id") -> int:
            if allowed is not None and not allowed:
                return 0
            if allowed is not None and not bank_col:
                # Agent 不得从无 bank 列的表读取总量（会泄漏 Observation/Knowledge/Relation 规模）
                return 0
            if allowed is None or not bank_col:
                return self._count(f"SELECT COUNT(*) FROM {table}")
            ph = ",".join("?" * len(allowed))
            return self._count(f"SELECT COUNT(*) FROM {table} WHERE {bank_col} IN ({ph})", tuple(allowed))

        counts = {
            "Memory": cnt("memories"),
            "Observation": self._count_observations(allowed),
            "Evidence": cnt("evidences"),
            "Claim": cnt("claims"),
            "Knowledge": self._count_knowledge(allowed),
            "Relation": cnt("memory_relations", None),
        }
        disc = _disclosure(access)
        if allowed is not None:
            disc["count_scope"] = "authorized_banks"
            disc["reason"] = disc.get("reason") or "no_raw_table_count_without_bank"
        else:
            disc["count_scope"] = "node_admin_diagnostic"
        return {"ok": True, "counts": counts, "disclosure": disc}

    def get(self, object_id: str, access: AccessContext) -> dict[str, Any]:
        env = self._load(object_id)
        if not env:
            raise ObjectUnavailable()
        bank = (env.get("ref") or {}).get("bank_id")
        if bank == "unknown":
            bank = None
        if not access.is_node_admin:
            kind = (env.get("ref") or {}).get("kind")
            if bank:
                if not _ok_bank(access, bank):
                    raise ObjectUnavailable()
            elif kind not in {"Observation", "Knowledge"}:
                raise ObjectUnavailable()
            elif not (_banks(access) or []):
                raise ObjectUnavailable()
        env["disclosure"] = _disclosure(access)
        env["permissions"] = {"read": True, "write": "memory.write" in (access.permissions or []) or access.is_node_admin}
        return env

    def list(
        self,
        access: AccessContext,
        *,
        kind: str = "",
        bank_id: str | None = None,
        cursor: str = "",
        limit: int = LIST_CAP,
    ) -> dict[str, Any]:
        limit = max(1, min(int(limit or LIST_CAP), LIST_CAP))
        allowed = _banks(access)
        if bank_id:
            if allowed is not None and bank_id not in allowed and not access.is_node_admin:
                return {"ok": True, "items": [], "next_cursor": None, "disclosure": _disclosure(access, reason="bank_denied")}
            banks = [bank_id]
        elif allowed is None:
            banks = None
        else:
            banks = allowed
        kind_key = str(kind or "").strip()
        items: list[dict[str, Any]] = []

        def _need() -> int:
            return max(0, limit + 1 - len(items))

        if kind_key == "Observation":
            items.extend(self._list_observations(access, cursor, _need()))
        elif kind_key == "Claim":
            items.extend(self._list_table("claims", from_claim_row, banks, cursor, _need(), "bank_id"))
        elif kind_key == "Evidence":
            items.extend(self._list_table("evidences", from_evidence_row, banks, cursor, _need(), "bank_id"))
        elif kind_key == "Knowledge":
            items.extend(self._list_knowledge(access, cursor, _need()))
        elif kind_key == "Memory":
            items.extend(self._list_memories(banks, cursor, _need()))
        else:
            sequence = (
                ("clm_", lambda c, n: self._list_table("claims", from_claim_row, banks, c, n, "bank_id")),
                ("evd_", lambda c, n: self._list_table("evidences", from_evidence_row, banks, c, n, "bank_id")),
                (
                    "kn_",
                    lambda c, n: self._list_knowledge(access, c, n),
                ),
                ("mem_", lambda c, n: self._list_memories(banks, c, n)),
            )
            started = not cursor
            for prefix, fetch in sequence:
                if not started:
                    if cursor.startswith(prefix):
                        started = True
                    else:
                        continue
                need = _need()
                if need <= 0:
                    break
                use_cursor = cursor if (cursor and cursor.startswith(prefix)) else ""
                items.extend(fetch(use_cursor, need))
                cursor = ""
        truncated = len(items) > limit
        page = items[:limit]
        next_cursor = page[-1]["ref"]["authority_id"] if truncated and page else None
        return {
            "ok": True,
            "items": page,
            "count": len(page),
            "next_cursor": next_cursor,
            "disclosure": _disclosure(access, truncated=truncated, reason="page_cap" if truncated else None),
        }

    def list_by_membership(
        self,
        access: AccessContext,
        *,
        kind: str,
        member_ids: set[str] | None = None,
        scenario_ids: list[str] | None = None,
        cursor: str = "",
        limit: int = LIST_CAP,
    ) -> dict[str, Any]:
        """List objects visible under scenario membership, without relying on global id prefix pages."""
        limit = max(1, min(int(limit or LIST_CAP), LIST_CAP))
        sids = [str(x) for x in (scenario_ids or []) if x]
        ids = sorted({str(x) for x in (member_ids or set()) if x})
        disc = _disclosure(access, reason="membership_index")
        if not sids and not ids:
            return {
                "ok": True,
                "items": [],
                "count": 0,
                "next_cursor": None,
                "disclosure": {**disc, "reason": "empty_membership_is_not_global"},
            }
        kind_key = str(kind or "").strip()
        fetch = limit + 1
        cur = str(cursor or "")
        hits: list[dict[str, Any]] = []
        with self.db.exclusive() as conn:
            mem_sql = ""
            mem_params: list[Any] = []
            if sids:
                ph = ",".join("?" * len(sids))
                mem_sql = f"SELECT object_id AS id FROM scenario_memberships WHERE status='confirmed' AND scenario_id IN ({ph})"
                mem_params = list(sids)
            else:
                conn.execute("CREATE TEMP TABLE IF NOT EXISTS _mne_mem_ids(id TEXT PRIMARY KEY)")
                conn.execute("DELETE FROM _mne_mem_ids")
                conn.executemany("INSERT OR IGNORE INTO _mne_mem_ids(id) VALUES (?)", [(i,) for i in ids])
                mem_sql = "SELECT id FROM _mne_mem_ids"
            params: list[Any] = []
            if kind_key == "Knowledge":
                if sids:
                    ph = ",".join("?" * len(sids))
                    sql = f"""SELECT k.* FROM knowledge_nodes k
                             WHERE lower(COALESCE(k.status,'')) NOT IN ('retired')
                               AND COALESCE(k.name,'') NOT IN ('sample-kn')
                               AND (
                                 EXISTS (
                                   SELECT 1 FROM scenario_memberships sm
                                   WHERE sm.object_id = k.id AND sm.status='confirmed'
                                     AND sm.scenario_id IN ({ph})
                                 )
                                 OR EXISTS (
                                   SELECT 1 FROM json_each(k.claim_ids_json) j
                                   JOIN scenario_memberships sm
                                     ON sm.object_id = j.value AND sm.status='confirmed'
                                    AND sm.scenario_id IN ({ph})
                                 )
                               )"""
                    params.extend(sids)
                    params.extend(sids)
                else:
                    sql = f"""SELECT k.* FROM knowledge_nodes k
                             WHERE lower(COALESCE(k.status,'')) NOT IN ('retired')
                               AND COALESCE(k.name,'') NOT IN ('sample-kn')
                               AND (k.id IN ({mem_sql})
                                OR EXISTS (
                                    SELECT 1 FROM json_each(k.claim_ids_json) j
                                    JOIN ({mem_sql}) m ON m.id = j.value
                                ))"""
                    params.extend(mem_params)
                    params.extend(mem_params)
                if cur.startswith("kn_"):
                    sql += " AND k.id > ?"
                    params.append(cur)
                mapper = from_knowledge_row
            elif kind_key == "Claim":
                sql = f"""SELECT * FROM claims WHERE id IN ({mem_sql})
                         AND (retracted_at IS NULL OR retracted_at='')
                         AND lower(COALESCE(lifecycle,'')) NOT IN ('retracted')
                         AND surface NOT LIKE '[music:%'"""
                params.extend(mem_params)
                if cur:
                    sql += " AND id > ?"
                    params.append(cur)
                mapper = from_claim_row
            elif kind_key == "Evidence":
                sql = f"""SELECT * FROM evidences WHERE id IN ({mem_sql})
                         AND lower(COALESCE(validation_state,'')) NOT IN ('revoked','invalidated')
                         AND COALESCE(producer,'') NOT IN ('local-cognitive-import')"""
                params.extend(mem_params)
                if cur:
                    sql += " AND id > ?"
                    params.append(cur)
                mapper = from_evidence_row
            elif kind_key == "Observation":
                sql = f"""SELECT * FROM observations WHERE id IN ({mem_sql})
                         AND COALESCE(producer,'') NOT IN ('local-cognitive-import')
                         AND COALESCE(json_extract(metadata_json,'$.local_projection'),0) IS NOT 1
                         AND COALESCE(data_ref,'') NOT LIKE 'local:cognitive_network:%'
                         AND content NOT LIKE '[music:%'"""
                params.extend(mem_params)
                if cur:
                    sql += " AND id > ?"
                    params.append(cur)
                mapper = from_observation_row
            elif kind_key == "Memory":
                sql = f"""SELECT * FROM memories WHERE id IN ({mem_sql})
                         AND lower(COALESCE(status,'')) NOT IN ('invalidated')
                         AND content NOT LIKE '[music:%'"""
                params.extend(mem_params)
                if cur:
                    sql += " AND id > ?"
                    params.append(cur)
                mapper = from_memory_row
            else:
                sql = ""
                mapper = None
            if sql and mapper:
                sql += " ORDER BY id LIMIT ?"
                params.append(fetch)
                raw_rows = [dict(r) for r in conn.execute(sql, tuple(params))]
                if kind_key == "Claim" and raw_rows:
                    cids = [str(r["id"]) for r in raw_rows]
                    ph_c = ",".join("?" * len(cids))
                    by: dict[str, list[str]] = {cid: [] for cid in cids}
                    for r in conn.execute(
                        f"""SELECT ce.claim_id, ce.evidence_ref FROM claim_evidence ce
                            JOIN evidences e ON e.id = ce.evidence_ref
                            WHERE ce.claim_id IN ({ph_c})
                              AND lower(COALESCE(e.validation_state,'')) NOT IN ('revoked','invalidated')
                              AND COALESCE(e.producer,'') NOT IN ('local-cognitive-import')
                            ORDER BY ce.created_at""",
                        tuple(cids),
                    ):
                        by.setdefault(str(r["claim_id"]), []).append(str(r["evidence_ref"]))
                    hits = [from_claim_row(r, evidence_refs=by.get(str(r["id"])) or []) for r in raw_rows]
                else:
                    hits = [mapper(r) for r in raw_rows]
        truncated = len(hits) > limit
        page = hits[:limit]
        next_cursor = page[-1]["ref"]["authority_id"] if truncated and page else None
        if truncated:
            disc["truncated"] = True
            disc["reason"] = "page_cap"
        return {
            "ok": True,
            "items": page,
            "count": len(page),
            "next_cursor": next_cursor,
            "disclosure": disc,
        }

    def list_scope_relations(
        self,
        access: AccessContext,
        *,
        member_ids: set[str] | None = None,
        scenario_ids: list[str] | None = None,
        limit: int = 200,
    ) -> dict[str, Any]:
        """Membership-touching memory_relations plus object-native citations.

        Knowledge.claim_ids, claim_evidence, and Evidence.source_ref(obs_*) are
        object fields, not independent Relation rows. relation_id stays empty.
        """
        limit = max(1, min(int(limit or 200), 200))
        sids = [str(x) for x in (scenario_ids or []) if x]
        ids = sorted({str(x) for x in (member_ids or set()) if x})
        disc = _disclosure(access, reason="scope_relations")
        scoped = scenario_ids is not None or member_ids is not None
        if scoped and not sids and not ids:
            return {"ok": True, "items": [], "nodes": [], "count": 0, "disclosure": {**disc, "reason": "empty_membership_is_not_global"}}
        sql = """SELECT * FROM memory_relations
                 WHERE (deleted_at IS NULL OR deleted_at='')"""
        params: list[Any] = []
        with self.db.exclusive() as conn:
            if sids:
                ph = ",".join("?" * len(sids))
                sql = f"""SELECT r.* FROM memory_relations r
                     WHERE (r.deleted_at IS NULL OR r.deleted_at='')
                       AND EXISTS (
                         SELECT 1 FROM scenario_memberships a
                         WHERE a.object_id = r.from_id AND a.status='confirmed'
                           AND a.scenario_id IN ({ph})
                       )
                       AND EXISTS (
                         SELECT 1 FROM scenario_memberships b
                         WHERE b.object_id = r.to_id AND b.status='confirmed'
                           AND b.scenario_id IN ({ph})
                       )"""
                params.extend(sids)
                params.extend(sids)
            elif member_ids is not None:
                conn.execute("CREATE TEMP TABLE IF NOT EXISTS _mne_mem_ids(id TEXT PRIMARY KEY)")
                conn.execute("DELETE FROM _mne_mem_ids")
                conn.executemany("INSERT OR IGNORE INTO _mne_mem_ids(id) VALUES (?)", [(i,) for i in ids])
                sql += """ AND from_id IN (SELECT id FROM _mne_mem_ids)
                            AND to_id IN (SELECT id FROM _mne_mem_ids)"""
            sql += " ORDER BY id DESC LIMIT ?"
            params.append(limit)
            rows = [dict(r) for r in conn.execute(sql, tuple(params))]
            mem_ids = sorted({
                str(nid)
                for r in rows
                for nid in (r.get("from_id"), r.get("to_id"))
                if str(nid or "").startswith("mem_")
            })
            dead: set[str] = set()
            if mem_ids:
                ph = ",".join("?" * len(mem_ids))
                found: set[str] = set()
                for hit in conn.execute(
                    f"SELECT id, status FROM memories WHERE id IN ({ph})",
                    tuple(mem_ids),
                ):
                    found.add(str(hit["id"]))
                    if str(hit["status"] or "").lower() == "invalidated":
                        dead.add(str(hit["id"]))
                dead.update(set(mem_ids) - found)
            rows = [
                r
                for r in rows
                if str(r.get("from_id") or "") not in dead and str(r.get("to_id") or "") not in dead
            ]
            cite_items: list[dict[str, Any]] = []
            remain = max(0, limit - len(rows))
            if sids and remain:
                ph = ",".join("?" * len(sids))
                kn_cap = min(remain, 80)
                cite_sql = f"""SELECT k.id AS from_id, j.value AS to_id
                    FROM scenario_memberships sm
                    JOIN knowledge_nodes k ON k.id = sm.object_id
                    JOIN json_each(k.claim_ids_json) j
                    JOIN scenario_memberships smc
                      ON smc.object_id = j.value AND smc.status='confirmed'
                     AND smc.scenario_id IN ({ph})
                    WHERE sm.status='confirmed' AND sm.scenario_id IN ({ph})
                      AND lower(COALESCE(k.status,'')) NOT IN ('retired')
                      AND COALESCE(k.name,'') NOT IN ('sample-kn')
                    LIMIT ?"""
                for r in conn.execute(cite_sql, (*sids, *sids, kn_cap)):
                    if r["from_id"] and r["to_id"]:
                        cite_items.append(
                            _object_citation(
                                src=str(r["from_id"]),
                                dst=str(r["to_id"]),
                                ctype="derived_from",
                                source="knowledge_claim_ids",
                                note="knowledge.claim_ids_json citation; not an independent memory_relations row",
                            )
                        )
                remain = max(0, limit - len(rows) - len(cite_items))
                ce_cap = min(remain, 80)
                if ce_cap:
                    ce_sql = f"""SELECT ce.claim_id AS from_id, ce.evidence_ref AS to_id
                        FROM claim_evidence ce
                        JOIN evidences e ON e.id = ce.evidence_ref
                        JOIN scenario_memberships smc
                          ON smc.object_id = ce.claim_id AND smc.status='confirmed'
                         AND smc.scenario_id IN ({ph})
                        JOIN scenario_memberships sme
                          ON sme.object_id = ce.evidence_ref AND sme.status='confirmed'
                         AND sme.scenario_id IN ({ph})
                        WHERE lower(COALESCE(e.validation_state,'')) NOT IN ('revoked','invalidated')
                          AND COALESCE(e.producer,'') NOT IN ('local-cognitive-import')
                        LIMIT ?"""
                    for r in conn.execute(ce_sql, (*sids, *sids, ce_cap)):
                        if r["from_id"] and r["to_id"]:
                            cite_items.append(
                                _object_citation(
                                    src=str(r["from_id"]),
                                    dst=str(r["to_id"]),
                                    ctype="derived_from",
                                    source="claim_evidence",
                                    note="claim_evidence citation; not an independent memory_relations row",
                                )
                            )
                remain = max(0, limit - len(rows) - len(cite_items))
                obs_cap = min(remain, 40)
                if obs_cap:
                    obs_sql = f"""SELECT e.source_ref AS from_id, e.id AS to_id
                        FROM evidences e
                        JOIN scenario_memberships sme
                          ON sme.object_id = e.id AND sme.status='confirmed'
                         AND sme.scenario_id IN ({ph})
                        JOIN scenario_memberships smo
                          ON smo.object_id = e.source_ref AND smo.status='confirmed'
                         AND smo.scenario_id IN ({ph})
                        WHERE e.source_ref LIKE 'obs_%'
                          AND lower(COALESCE(e.validation_state,'')) NOT IN ('revoked','invalidated')
                          AND COALESCE(e.producer,'') NOT IN ('local-cognitive-import')
                        LIMIT ?"""
                    for r in conn.execute(obs_sql, (*sids, *sids, obs_cap)):
                        if r["from_id"] and r["to_id"]:
                            cite_items.append(
                                _object_citation(
                                    src=str(r["from_id"]),
                                    dst=str(r["to_id"]),
                                    ctype="evidenced_by",
                                    source="evidence_source_ref",
                                    note="evidence.source_ref observation citation; not an independent memory_relations row",
                                )
                            )
                remain = max(0, limit - len(rows) - len(cite_items))
                me_cap = min(remain, 40)
                if me_cap:
                    me_sql = f"""SELECT me.observation_id AS from_id, me.memory_id AS to_id, me.relation AS rel
                        FROM memory_evidence me
                        JOIN observations o ON o.id = me.observation_id
                        JOIN memories m ON m.id = me.memory_id
                        WHERE EXISTS (
                            SELECT 1 FROM scenario_memberships smo
                            WHERE smo.object_id = me.observation_id AND smo.status='confirmed'
                              AND smo.scenario_id IN ({ph})
                        )
                        AND EXISTS (
                            SELECT 1 FROM scenario_memberships smm
                            WHERE smm.object_id = me.memory_id AND smm.status='confirmed'
                              AND smm.scenario_id IN ({ph})
                        )
                        AND COALESCE(o.producer,'') NOT IN ('local-cognitive-import')
                        AND COALESCE(json_extract(o.metadata_json,'$.local_projection'),0) IS NOT 1
                        AND o.content NOT LIKE '[music:%'
                        AND lower(COALESCE(m.status,'')) NOT IN ('invalidated')
                        AND m.content NOT LIKE '[music:%'
                        LIMIT ?"""
                    for r in conn.execute(me_sql, (*sids, *sids, me_cap)):
                        if r["from_id"] and r["to_id"]:
                            raw = str(r["rel"] or "supports").strip() or "supports"
                            cite_items.append(
                                _object_citation(
                                    src=str(r["from_id"]),
                                    dst=str(r["to_id"]),
                                    ctype=raw,
                                    source="memory_evidence",
                                    note="memory_evidence legacy bridge; not an independent memory_relations row",
                                )
                            )
        items = [relation_envelope(r) for r in rows]
        items.extend(cite_items)
        buckets: dict[str, list[str]] = {k: [] for k in ("evd", "obs", "clm", "kn", "mem", "other")}
        seen_ends: set[str] = set()
        for it in items:
            for nid in (str(it.get("from") or ""), str(it.get("to") or "")):
                if not nid or nid in seen_ends:
                    continue
                seen_ends.add(nid)
                key = "other"
                for pref, name in (("evd_", "evd"), ("obs_", "obs"), ("clm_", "clm"), ("kn_", "kn"), ("mem_", "mem")):
                    if nid.startswith(pref):
                        key = name
                        break
                buckets[key].append(nid)
        ends: list[str] = []
        order = ("evd", "obs", "clm", "kn", "mem", "other")
        while len(ends) < 80 and any(buckets[k] for k in order):
            for k in order:
                if buckets[k]:
                    ends.append(buckets[k].pop(0))
                if len(ends) >= 80:
                    break
        nodes: list[dict[str, Any]] = []
        for nid in ends:
            try:
                nodes.append(self.get(nid, access))
            except ObjectUnavailable:
                kind, table = kind_from_id(nid)
                nodes.append(
                    {
                        "ref": {"authority_id": nid, "kind": kind, "source_table": table, "bank_id": "unknown"},
                        "title": nid,
                        "governance_state": "Unknown",
                        "disclosure": {"reason": "unavailable", "truncated": False},
                    }
                )
        return {
            "ok": True,
            "items": items,
            "nodes": nodes,
            "count": len(items),
            "disclosure": {**disc, "truncated": len(rows) >= limit, "reason": "relation_cap" if len(rows) >= limit else disc.get("reason")},
        }

    def relations(self, object_id: str, access: AccessContext) -> dict[str, Any]:
        self.get(object_id, access)
        rows = self._rows(
            "SELECT * FROM memory_relations WHERE (from_id=? OR to_id=?) AND (deleted_at IS NULL OR deleted_at='') ORDER BY id LIMIT 200",
            (object_id, object_id),
        )
        items = [relation_envelope(r) for r in rows]
        return {
            "ok": True,
            "items": items,
            "count": len(items),
            "disclosure": _disclosure(access, truncated=len(rows) >= 200, reason="relation_cap" if len(rows) >= 200 else None),
        }

    def neighborhood(self, object_id: str, access: AccessContext, *, hops: int = 1) -> dict[str, Any]:
        root = self.get(object_id, access)
        hops = 1 if hops not in (1, 2) else hops
        frontier = {object_id}
        seen = {object_id}
        edges: list[dict[str, Any]] = []
        nodes = {object_id: root}
        truncated = False
        for _ in range(hops):
            nxt: set[str] = set()
            if len(nodes) >= NEIGHBORHOOD_CAP:
                truncated = True
                break
            for oid in list(frontier):
                rels = self._rows(
                    "SELECT * FROM memory_relations WHERE (from_id=? OR to_id=?) AND (deleted_at IS NULL OR deleted_at='') ORDER BY id LIMIT ?",
                    (oid, oid, NEIGHBORHOOD_CAP),
                )
                for row in rels:
                    env = relation_envelope(row)
                    edges.append(env)
                    for end in (env["from"], env["to"]):
                        if not end or end in seen:
                            continue
                        seen.add(end)
                        nxt.add(end)
                        if len(nodes) >= NEIGHBORHOOD_CAP:
                            truncated = True
                            break
                        try:
                            nodes[end] = self.get(end, access)
                        except ObjectUnavailable:
                            nodes[end] = {
                                "ref": {"authority_id": end, "kind": kind_from_id(end)[0], "source_table": kind_from_id(end)[1]},
                                "title": end,
                                "disclosure": {"reason": "unavailable", "truncated": False},
                            }
                here = nodes.get(oid) or {}
                here_kind = str((here.get("ref") or {}).get("kind") or "")
                cites: list[tuple[str, str, str, str, str]] = []
                if here_kind == "Knowledge":
                    cites = [
                        (oid, str(x), "derived_from", "knowledge_claim_ids", "knowledge.claim_ids_json citation; not an independent memory_relations row")
                        for x in (here.get("evidence_refs") or [])
                        if x
                    ]
                elif here_kind == "Claim":
                    cites = [
                        (oid, str(x), "derived_from", "claim_evidence", "claim_evidence citation; not an independent memory_relations row")
                        for x in (here.get("evidence_refs") or [])
                        if x
                    ]
                elif here_kind == "Evidence":
                    raw = str(here.get("raw_status") or "").lower()
                    prod = str(((here.get("provenance") or {}).get("producer") or ""))
                    obs = str(((here.get("provenance") or {}).get("source_ref") or ((here.get("source_refs") or [None])[0]) or ""))
                    if raw not in {"revoked", "invalidated"} and prod != "local-cognitive-import" and obs.startswith("obs_"):
                        cites = [(obs, oid, "evidenced_by", "evidence_source_ref", "evidence.source_ref observation citation; not an independent memory_relations row")]
                elif oid.startswith("obs_"):
                    cites = [
                        (oid, str(r["memory_id"]), str(r["relation"] or "supports"), "memory_evidence", "memory_evidence legacy bridge; not an independent memory_relations row")
                        for r in self._rows("SELECT memory_id, relation FROM memory_evidence WHERE observation_id=? LIMIT 12", (oid,))
                        if r["memory_id"]
                    ]
                elif oid.startswith("mem_"):
                    cites = [
                        (str(r["observation_id"]), oid, str(r["relation"] or "supports"), "memory_evidence", "memory_evidence legacy bridge; not an independent memory_relations row")
                        for r in self._rows("SELECT observation_id, relation FROM memory_evidence WHERE memory_id=? LIMIT 12", (oid,))
                        if r["observation_id"]
                    ]
                for src, dst, ctype, source, note in cites:
                    edges.append(_object_citation(src=src, dst=dst, ctype=ctype, source=source, note=note))
                    end = dst if src == oid else src
                    if end in seen:
                        continue
                    seen.add(end)
                    nxt.add(end)
                    if len(nodes) >= NEIGHBORHOOD_CAP:
                        truncated = True
                        break
                    try:
                        nodes[end] = self.get(end, access)
                    except ObjectUnavailable:
                        nodes[end] = {
                            "ref": {"authority_id": end, "kind": kind_from_id(end)[0], "source_table": kind_from_id(end)[1]},
                            "title": end,
                            "disclosure": {"reason": "unavailable", "truncated": False},
                        }
                if truncated:
                    break
            frontier = nxt
        return {
            "ok": True,
            "root": object_id,
            "hops": hops,
            "nodes": list(nodes.values()),
            "edges": edges,
            "disclosure": _disclosure(access, truncated=truncated, reason="neighborhood_cap" if truncated else None),
        }

    def lineage(self, object_id: str, access: AccessContext) -> dict[str, Any]:
        env = self.get(object_id, access)
        kind = (env.get("ref") or {}).get("kind")
        items: list[dict[str, Any]] = []
        epistemic: list[dict[str, Any]] = []
        if kind == "Claim":
            rows = self._rows("SELECT * FROM claim_evidence WHERE claim_id=? ORDER BY created_at", (object_id,))
            for row in rows:
                ref = row.get("evidence_ref")
                try:
                    ev = self.get(str(ref), access) if ref else {"raw": dict(row)}
                except ObjectUnavailable:
                    ev = {"ref": {"authority_id": ref, "kind": "Unknown"}, "disclosure": {"reason": "unavailable"}}
                items.append(ev)
            rel_pack = self.relations(object_id, access)
            for rel in rel_pack.get("items") or []:
                ctype = str(rel.get("canonical_type") or rel.get("relation_type") or "")
                if ctype in {"supports", "contradicts", "qualifies", "supersedes", "derived_from"}:
                    epistemic.append(rel)
        elif kind == "Evidence":
            items.append(env)
        elif kind == "Memory":
            rows = self._rows("SELECT * FROM memory_evidence WHERE memory_id=? LIMIT 50", (object_id,))
            items = [{"observation_id": r.get("observation_id"), "relation": r.get("relation")} for r in rows]
        timeline = self.timeline(object_id, access).get("items") or []
        return {
            "ok": True,
            "object_id": object_id,
            "kind": kind,
            "title": env.get("title"),
            "items": items,
            "epistemic_relations": epistemic,
            "timeline": timeline,
            "impact_preview": "revalidation_not_auto_overwrite",
            "verified_is_not_absolute_truth": True,
            "disclosure": _disclosure(access),
        }

    def timeline(self, object_id: str, access: AccessContext) -> dict[str, Any]:
        self.get(object_id, access)
        events: list[dict[str, Any]] = []
        kind, _ = kind_from_id(object_id)
        if kind in {"Memory", "Observation", "Unknown"}:
            events.extend(
                {"at": r.get("created_at"), "version": r.get("version"), "kind": "memory_version"}
                for r in self._rows(
                    "SELECT version, created_at FROM memory_versions WHERE memory_id=? ORDER BY version",
                    (object_id,),
                )
            )
        if kind == "Claim":
            events.extend(
                {
                    "at": r.get("created_at"),
                    "from": r.get("from_status"),
                    "to": r.get("to_status"),
                    "kind": "claim_lifecycle",
                }
                for r in self._rows(
                    "SELECT * FROM claim_lifecycle_events WHERE claim_id=? ORDER BY created_at",
                    (object_id,),
                )
            )
        return {"ok": True, "object_id": object_id, "items": events, "disclosure": _disclosure(access)}

    def _load(self, object_id: str) -> dict[str, Any] | None:
        kind, table = kind_from_id(object_id)
        if table == "memories" or object_id.startswith("mem_"):
            row = self._row("SELECT * FROM memories WHERE id=?", (object_id,))
            return from_memory_row(row) if row else None
        if table == "observations" or object_id.startswith("obs_"):
            row = self._row("SELECT * FROM observations WHERE id=?", (object_id,))
            return from_observation_row(row) if row else None
        if table == "evidences":
            row = self._row("SELECT * FROM evidences WHERE id=?", (object_id,))
            return from_evidence_row(row) if row else None
        if table == "claims":
            row = self._row("SELECT * FROM claims WHERE id=?", (object_id,))
            if not row:
                return None
            refs = [r["evidence_ref"] for r in self._rows("SELECT evidence_ref FROM claim_evidence WHERE claim_id=?", (object_id,))]
            return from_claim_row(row, evidence_refs=refs)
        if table == "knowledge_nodes":
            row = self._row("SELECT * FROM knowledge_nodes WHERE id=?", (object_id,))
            return from_knowledge_row(row) if row else None
        row = self._row("SELECT * FROM memories WHERE id=?", (object_id,))
        return from_memory_row(row) if row else None

    def _scope_list(self, access: AccessContext, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if access.is_node_admin:
            return items
        out: list[dict[str, Any]] = []
        for env in items:
            bank = (env.get("ref") or {}).get("bank_id")
            if bank in (None, "", "unknown"):
                continue
            if _ok_bank(access, str(bank)):
                out.append(env)
        return out

    def _list_memories(self, banks: list[str] | None, cursor: str, limit: int) -> list[dict[str, Any]]:
        sql = "SELECT * FROM memories"
        params: list[Any] = []
        clauses: list[str] = [
            "lower(COALESCE(status,'')) NOT IN ('invalidated')",
            "content NOT LIKE '[music:%'",
        ]
        if banks:
            clauses.append(f"bank_id IN ({','.join('?' * len(banks))})")
            params.extend(banks)
        if cursor.startswith("mem_"):
            clauses.append("id > ?")
            params.append(cursor)
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY id LIMIT ?"
        params.append(max(1, limit))
        return [from_memory_row(r) for r in self._rows(sql, tuple(params))]

    def _ph(self, banks: list[str]) -> str:
        return ",".join("?" * len(banks))

    def _count_observations(self, allowed: list[str] | None) -> int:
        if allowed is None:
            return self._count("SELECT COUNT(*) FROM observations")
        if not allowed:
            return 0
        ph = self._ph(allowed)
        return self._count(
            f"""SELECT COUNT(DISTINCT o.id) FROM observations o
                LEFT JOIN memory_evidence me ON me.observation_id = o.id
                LEFT JOIN memories m ON m.id = me.memory_id
                WHERE json_extract(o.metadata_json, '$.bank_id') IN ({ph})
                   OR m.bank_id IN ({ph})""",
            tuple(allowed) + tuple(allowed),
        )

    def _count_knowledge(self, allowed: list[str] | None) -> int:
        if allowed is None:
            return self._count("SELECT COUNT(*) FROM knowledge_nodes")
        if not allowed:
            return 0
        ph = self._ph(allowed)
        return self._count(
            f"""SELECT COUNT(DISTINCT k.id) FROM knowledge_nodes k
                WHERE json_extract(k.scope_json, '$.bank_id') IN ({ph})
                   OR EXISTS (
                        SELECT 1 FROM json_each(k.claim_ids_json) j
                        JOIN claims c ON c.id = j.value
                        WHERE c.bank_id IN ({ph})
                   )""",
            tuple(allowed) + tuple(allowed),
        )

    def _list_observations(self, access: AccessContext, cursor: str, limit: int) -> list[dict[str, Any]]:
        allowed = _banks(access)
        sql = "SELECT DISTINCT o.* FROM observations o"
        params: list[Any] = []
        clauses: list[str] = [
            "COALESCE(o.producer,'') NOT IN ('local-cognitive-import')",
            "COALESCE(json_extract(o.metadata_json,'$.local_projection'),0) IS NOT 1",
            "COALESCE(o.data_ref,'') NOT LIKE 'local:cognitive_network:%'",
            "o.content NOT LIKE '[music:%'",
        ]
        if allowed is not None:
            if not allowed:
                return []
            ph = self._ph(allowed)
            sql += """ LEFT JOIN memory_evidence me ON me.observation_id = o.id
                       LEFT JOIN memories m ON m.id = me.memory_id"""
            clauses.append(
                f"(json_extract(o.metadata_json, '$.bank_id') IN ({ph}) OR m.bank_id IN ({ph}))"
            )
            params.extend(allowed)
            params.extend(allowed)
        if cursor.startswith("obs_"):
            clauses.append("o.id > ?")
            params.append(cursor)
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY o.id LIMIT ?"
        params.append(max(1, limit))
        return [from_observation_row(r) for r in self._rows(sql, tuple(params))]

    def _list_knowledge(self, access: AccessContext, cursor: str, limit: int) -> list[dict[str, Any]]:
        allowed = _banks(access)
        sql = "SELECT k.* FROM knowledge_nodes k"
        params: list[Any] = []
        clauses: list[str] = []
        if allowed is not None:
            if not allowed:
                return []
            ph = self._ph(allowed)
            clauses.append(
                f"""(json_extract(k.scope_json, '$.bank_id') IN ({ph})
                    OR EXISTS (
                        SELECT 1 FROM json_each(k.claim_ids_json) j
                        JOIN claims c ON c.id = j.value
                        WHERE c.bank_id IN ({ph})
                    ))"""
            )
            params.extend(allowed)
            params.extend(allowed)
        if cursor.startswith("kn_"):
            clauses.append("k.id > ?")
            params.append(cursor)
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY k.id LIMIT ?"
        params.append(max(1, limit))
        return [from_knowledge_row(r) for r in self._rows(sql, tuple(params))]

    def _list_table(self, table, mapper, banks, cursor, limit, bank_col):
        sql = f"SELECT * FROM {table}"
        params: list[Any] = []
        clauses: list[str] = []
        if banks and bank_col:
            clauses.append(f"{bank_col} IN ({','.join('?' * len(banks))})")
            params.extend(banks)
        if cursor:
            clauses.append("id > ?")
            params.append(cursor)
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY id LIMIT ?"
        params.append(max(1, limit))
        return [mapper(r) for r in self._rows(sql, tuple(params))]
