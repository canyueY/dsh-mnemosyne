"""SenseNow evidence import. Integrity is verified; source truth is not.

Observation/Evidence/Claim use their existing Core stores. Versioned Relation,
MemoryText and receipt envelopes use the existing cognition_runs ledger.
No remote URLs or host paths are opened by the server.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import wave
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import Body, Depends, HTTPException, Request

from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.domain.models import ObservationIn, SourceKind
from cognitive_memory.evidence.object_store import EvidenceObjectStore
from cognitive_memory.governance.access import make_access_dep, resolve_access
from cognitive_memory.ingestion import ingest_observation
from cognitive_memory.perception.run import perceive
from cognitive_memory.perception.sensenow_conflict import (
    ConflictFunnelConfig,
    evaluate_non_numeric_conflict,
    rank_topk_candidates,
)

PROTOCOL = "sensenow.capture.v1"


def fail(code, status=422):
    raise HTTPException(status_code=status, detail={"code": code})


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def validate(body):
    if not isinstance(body, dict) or set(body) - {"protocol", "bank_id", "scope", "video_key", "index_version", "idempotency_key", "claim", "evidence"}:
        fail("invalid_capture_envelope")
    if body.get("protocol") != PROTOCOL:
        fail("unsupported_capture_protocol")
    for key in ("bank_id", "scope", "video_key", "index_version", "idempotency_key"):
        if not isinstance(body.get(key), str) or not body[key].strip() or len(body[key]) > 256:
            fail("invalid_" + key)
    if body.get("claim") is not None and (not isinstance(body["claim"], str) or not body["claim"].strip() or len(body["claim"]) > 2000):
        fail("invalid_claim")
    items = body.get("evidence")
    if not isinstance(items, list) or not 1 <= len(items) <= 8:
        fail("capture_evidence_budget")
    checked, seen, total = [], set(), 0
    for item in items:
        if not isinstance(item, dict) or set(item) - {"id", "ref", "kind", "start_ms", "end_ms", "index_content_hash", "text", "content_base64", "sha256", "provenance"}:
            fail("invalid_evidence_envelope")
        eid = item.get("id")
        if not isinstance(eid, str) or not eid or len(eid) > 80 or eid in seen or any(x in eid for x in ("/", "\\", "..")):
            fail("invalid_or_duplicate_evidence_id")
        seen.add(eid)
        if not isinstance(item.get("ref"), str) or not item["ref"].startswith("evidence://" + body["video_key"] + "/") or len(item["ref"]) > 1024:
            fail("invalid_evidence_locator")
        for field in ("start_ms", "end_ms"):
            v = item.get(field)
            if type(v) not in (int, float) or not math.isfinite(v) or v < 0:
                fail("invalid_evidence_time")
        if item["end_ms"] < item["start_ms"]:
            fail("invalid_evidence_time")
        kind = item.get("kind")
        index_hash_verified = False
        if kind == "frame":
            try:
                from PIL import Image
            except ImportError:
                fail("frame_decoder_unavailable", 503)
            if "text" in item or not isinstance(item.get("content_base64"), str) or len(item["content_base64"]) > 2800000:
                fail("invalid_frame_payload")
            try:
                data = base64.b64decode(item["content_base64"], validate=True)
                with Image.open(io.BytesIO(data)) as image:
                    if image.format != "PNG" or image.width * image.height > 16777216:
                        fail("invalid_frame_format")
                    image.verify()
                upstream = item.get("index_content_hash")
                if not isinstance(upstream, str) or not upstream.startswith("sha256:"):
                    fail("frame_index_hash_required")
                with Image.open(io.BytesIO(data)) as image:
                    rgb_hash = hashlib.sha256(image.convert("RGB").tobytes()).hexdigest()
                if upstream[7:] not in {rgb_hash, hashlib.sha256(data).hexdigest()}:
                    fail("frame_index_hash_mismatch")
                index_hash_verified = True
            except (ValueError, OSError, Image.DecompressionBombError):
                fail("invalid_frame_payload")
        elif kind == "audio":
            if "text" in item or not isinstance(item.get("content_base64"), str) or len(item["content_base64"]) > 2800000:
                fail("invalid_audio_payload")
            try:
                data = base64.b64decode(item["content_base64"], validate=True)
                with wave.open(io.BytesIO(data), "rb") as audio:
                    if audio.getsampwidth() != 2 or audio.getnchannels() not in (1, 2) or not 8000 <= audio.getframerate() <= 192000:
                        fail("invalid_audio_format")
                    if not 0 < audio.getnframes() / audio.getframerate() <= 30:
                        fail("invalid_audio_duration")
                    expected = audio.getnframes() * audio.getnchannels() * audio.getsampwidth()
                    if len(audio.readframes(audio.getnframes())) != expected:
                        fail("truncated_audio")
                if item.get("index_content_hash") != "sha256:" + hashlib.sha256(data).hexdigest():
                    fail("audio_index_hash_mismatch")
                index_hash_verified = True
            except (ValueError, OSError, EOFError, wave.Error):
                fail("invalid_audio_payload")
        elif kind in {"subtitle", "asr", "ocr", "uia"}:
            if "content_base64" in item or not isinstance(item.get("text"), str) or not item["text"].strip() or len(item["text"]) > 16000:
                fail("invalid_text_payload")
            data = item["text"].encode("utf-8")
        else:
            fail("unsupported_evidence_kind")
        total += len(data)
        if len(data) > 2 * 1024 * 1024 or total > 8 * 1024 * 1024:
            fail("capture_byte_budget", 413)
        if hashlib.sha256(data).hexdigest() != item.get("sha256"):
            fail("evidence_hash_mismatch")
        try:
            provenance_size = len(json.dumps(item.get("provenance"), allow_nan=False))
        except (ValueError, TypeError):
            fail("invalid_provenance")
        if not isinstance(item.get("provenance"), dict) or provenance_size > 8000:
            fail("invalid_provenance")
        checked.append({**item, "index_hash_verified": index_hash_verified})
    by_id = {item["id"]: item for item in checked}
    for item in checked:
        provenance = item["provenance"]
        if item["kind"] == "uia":
            anchor_id = provenance.get("paired_frame_id")
            anchor = by_id.get(anchor_id) if isinstance(anchor_id, str) else None
            if (provenance.get("channel") != "uia" or not anchor or anchor["kind"] != "frame"
                or anchor["sha256"] != provenance.get("paired_frame_sha256")
                or item["start_ms"] != anchor["start_ms"] or item["end_ms"] != anchor["end_ms"]):
                fail("uia_frame_pair_mismatch")
        parents = provenance.get("derived_from")
        if item["kind"] == "ocr" or parents is not None:
            hashes = provenance.get("source_sha256")
            if not isinstance(parents, list) or not 1 <= len(parents) <= 8 or not all(isinstance(p, str) for p in parents) or not isinstance(hashes, list) or len(hashes) != len(parents):
                fail("recognition_source_required")
            required = "frame" if item["kind"] == "ocr" else "audio"
            if item["kind"] not in {"ocr", "asr"} or any(p not in by_id or by_id[p]["kind"] != required or by_id[p]["sha256"] != h for p, h in zip(parents, hashes)):
                fail("recognition_source_mismatch")
            if any(item["start_ms"] < by_id[p]["start_ms"] or item["end_ms"] > by_id[p]["end_ms"] for p in parents):
                fail("recognition_time_outside_source")
    return checked


def register_sensenow_routes(app, service, pref):
    write = make_access_dep(permission="memory.write", resource="cognition.sensenow.capture")
    read = make_access_dep(permission="memory.read", resource="cognition.sensenow.get")

    @app.post(f"{pref}/cognition/sensenow/captures")
    def capture(request: Request, body: dict = Body(...), access=Depends(write)):
        if access.is_node_admin:
            fail("capture_agent_required", 403)
        items = validate(body)
        bank = body["bank_id"]
        if bank not in (access.banks or []):
            fail("capture_bank_denied", 403)
        body_hash = digest(body)
        key = "sensenow:" + digest([access.actor_id, "capture", body["idempotency_key"]])
        now = datetime.now(timezone.utc).isoformat()
        run_id = "sn_" + uuid4().hex
        evidence_store, claims = EvidenceObjectStore(service.db), ClaimStore(service.db)
        with service.db.transaction() as conn:
            # Serialize the final authority check with all writes and revocation.
            access = resolve_access(request, permission="memory.write", resource="cognition.sensenow.capture", allow_node=False)
            if bank not in (access.banks or []):
                fail("capture_bank_denied", 403)
            old = conn.execute("SELECT body_json FROM cognition_runs WHERE bank_id=? AND idempotency_key=?", (bank, key)).fetchone()
            if old:
                receipt = json.loads(old[0])
                if receipt["payload_sha256"] != body_hash:
                    fail("capture_version_conflict", 409)
                return {**receipt, "idempotent": True}

            def envelope(obj):
                conn.execute("INSERT INTO cognition_runs(id,bank_id,revision,body_json,created_at) VALUES (?,?,1,?,?)",
                    (obj["id"], bank, json.dumps(obj, ensure_ascii=False), now))

            observations, evidences, texts, relations = [], [], [], []
            root = "sense-now:" + body["video_key"]
            for item in items:
                provenance = {"adapter": "sense-now", "adapter_version": "1", "video_key": body["video_key"],
                    "modality": item["kind"], "epistemic": "machine_transcription" if item["kind"] in {"ocr", "asr"} else "source_material",
                    "index_version": body["index_version"], "source_ref": {"source_id": item["ref"],
                        "root_source_id": root, "revision": body["index_version"],
                        "locator": {"start_ms": item["start_ms"], "end_ms": item["end_ms"]}}, "source_refs": [item["ref"]],
                    "locator": {"start_ms": item["start_ms"], "end_ms": item["end_ms"]},
                    "event_time": None, "confidence": None, "status": "NeedsReview", "inferred": False,
                    "transport_sha256": item["sha256"], "index_content_hash": item.get("index_content_hash"),
                    "index_hash_verified": item["index_hash_verified"], "source_artifact_verified": bool(item["provenance"].get("derived_from")),
                    "origin_verified": False, "bank_id": bank,
                    "scope": body["scope"], "reported_provenance": item["provenance"]}
                # The existing ingestion policy, shallow lifecycle and audit remain in force.
                content = item.get("text") or ("SenseNow " + item["kind"] + " " + item["ref"])
                from cognitive_memory.governance.policy import PolicyDeniedError
                from cognitive_memory.governance.ingestion import IngestionGovernanceError
                try:
                    obs = ingest_observation(service, ObservationIn(source_kind=SourceKind.VIDEO_OBSERVATION,
                        content=content, producer="sense-now", occurred_at=None, agent_id=access.actor_id,
                        correlation_id=run_id, data_ref=item["ref"], metadata=provenance))
                except PolicyDeniedError as exc:
                    fail(exc.code, 403)
                except IngestionGovernanceError:
                    fail("capture_ingestion_review_required", 403)
                observations.append(obs.id)
                packet = json.dumps({"transport_sha256": item["sha256"], "source_ref": item["ref"],
                    "source_evidence_id": item["id"], "start_ms": item["start_ms"], "end_ms": item["end_ms"],
                    "index_version": body["index_version"]}, sort_keys=True, ensure_ascii=False)
                ev = evidence_store.create(source_type="video_observation", source_ref=item["ref"], bank_id=bank,
                    producer="sense-now", root_source_id=root, content_for_fingerprint=packet,
                    validation_state="unverified", metadata={**provenance, "observation_id": obs.id,
                        "content_base64": item.get("content_base64"), "text": item.get("text")})["evidence"]
                evidences.append(ev["id"])
                text_id = "mtx_" + uuid4().hex
                envelope({"id": text_id, "type": "MemoryText", "layer": "L3", "observation_id": obs.id,
                    "evidence_id": ev["id"], "text": content, **provenance})
                texts.append(text_id)
                relations.append({"from": ev["id"], "to": obs.id, "relation_type": "observed_by", "evidence_ids": [ev["id"]]})
                relations.append({"from": text_id, "to": obs.id, "relation_type": "extracted_from", "evidence_ids": [ev["id"]]})
            mapped = {item["id"]: eid for item, eid in zip(items, evidences)}
            for item, eid in zip(items, evidences):
                for parent in item["provenance"].get("derived_from", []):
                    relations.append({"from": eid, "to": mapped[parent], "relation_type": "derived_from", "evidence_ids": [eid, mapped[parent]]})
                if item["kind"] == "uia":
                    paired = mapped[item["provenance"]["paired_frame_id"]]
                    relations.append({"from": eid, "to": paired, "relation_type": "related", "evidence_ids": [eid, paired]})
            claim_id = None
            if body.get("claim"):
                proposed = claims.propose_from_text(body["claim"], bank_id=bank,
                    scope={"scope": body["scope"], "inferred": True, "modality": "candidate",
                        "source_run_id": run_id, "valid_time": None, "confidence": None})
                if not proposed.get("ok") or not proposed.get("persisted"):
                    fail("claim_proposal_failed", 409)
                claim_id = proposed["claim_id"]
                for eid in evidences:
                    link = claims.attach_evidence(claim_id, eid, role="qualifies", independent=False)
                    if not link.get("ok"):
                        fail("claim_evidence_link_failed", 409)
                    relations.append({"from": eid, "to": claim_id, "relation_type": "qualifies", "evidence_ids": [eid]})
            relation_ids = []
            for relation in relations:
                rid = "rel_" + uuid4().hex
                envelope({"id": rid, "relation_id": rid, "type": "Relation", **relation,
                    "direction": "forward", "polarity": "positive", "confidence": None,
                    "valid_from": None, "valid_to": None, "source_refs": [x["ref"] for x in items],
                    "audit_ref": run_id, "scope": body["scope"], "status": "candidate", "version": 1})
                relation_ids.append(rid)
            run = perceive({"text": "\n".join(x.get("text", "") for x in items),
                "media_refs": [x["ref"] for x in items if x["kind"] == "frame"]},
                provider=lambda _: {"mode": "real", "items": [{"ref": x["ref"], "modality": x["kind"],
                    "integrity_checked": True, "semantic_analysis": "unavailable"} for x in items]})
            receipt = {"ok": True, "saved": True, "idempotent": False, "protocol": PROTOCOL,
                "run_id": run_id, "bank_id": bank, "scope": body["scope"], "actor_id": access.actor_id,
                "payload_sha256": body_hash, "index_version": body["index_version"], "video_key": body["video_key"],
                "observation_ids": observations, "evidence_ids": evidences, "memory_text_ids": texts,
                "claim_id": claim_id, "relation_ids": relation_ids, "perception": run,
                "source_refs": [x["ref"] for x in items], "status": "NeedsReview", "confidence": None,
                "auto_verified": False, "knowledge_activated": False, "semantic_vision_evaluated": False,
                "request_id": request.headers.get("x-request-id"), "recorded_at": now, "event_time": None}
            conn.execute("INSERT INTO cognition_runs(id,bank_id,revision,idempotency_key,body_json,created_at) VALUES (?,?,1,?,?,?)",
                (run_id, bank, key, json.dumps(receipt, ensure_ascii=False), now))
        return receipt

    @app.get(f"{pref}/cognition/sensenow/captures/{{run_id}}")
    def get_capture(run_id: str, access=Depends(read)):
        if access.is_node_admin:
            fail("capture_agent_required", 403)
        with service.db.exclusive() as conn:
            row = conn.execute("SELECT bank_id,body_json FROM cognition_runs WHERE id=?", (run_id,)).fetchone()
        if not row or row["bank_id"] not in (access.banks or []):
            fail("capture_not_found", 404)
        result = json.loads(row["body_json"])
        if result.get("protocol") != PROTOCOL or result.get("actor_id") != access.actor_id:
            fail("capture_not_found", 404)
        if result.get("revoked"):
            fail("capture_revoked", 403)
        return result

    def _require_agent_bank(access, bank_id, *, status_on_denied=403):
        if access.is_node_admin:
            fail("capture_agent_required", 403)
        if not isinstance(bank_id, str) or not bank_id.strip() or len(bank_id) > 256:
            fail("invalid_bank_id", 422)
        if bank_id not in (access.banks or []):
            fail("capture_bank_denied", status_on_denied)

    @app.post(f"{pref}/cognition/sensenow/revocations")
    def revoke_source(request: Request, body: dict = Body(...), access=Depends(make_access_dep(permission="memory.write", resource="cognition.sensenow.revoke"))):
        if not isinstance(body, dict) or set(body) - {"bank_id", "root_source_id", "reason"}:
            fail("invalid_revocation_envelope")
        bank = body.get("bank_id")
        _require_agent_bank(access, bank)
        root_source_id = body.get("root_source_id")
        if not isinstance(root_source_id, str) or not root_source_id.strip() or len(root_source_id) > 512:
            fail("invalid_root_source_id")
        reason = body.get("reason")
        if reason is not None and (not isinstance(reason, str) or len(reason) > 512):
            fail("invalid_reason")
        now = datetime.now(timezone.utc).isoformat()
        rev_id = "snrev_" + uuid4().hex
        video_key = root_source_id[len("sense-now:"):] if root_source_id.startswith("sense-now:") else None
        with service.db.transaction() as conn:
            access = resolve_access(request, permission="memory.write", resource="cognition.sensenow.revoke", allow_node=False)
            _require_agent_bank(access, bank)
            ev_rows = conn.execute(
                "SELECT id, metadata_json FROM evidences WHERE bank_id=? AND root_source_id=? AND producer='sense-now'",
                (bank, root_source_id),
            ).fetchall()
            revoked_evidence_ids = []
            for row in ev_rows:
                meta = json.loads(row["metadata_json"] or "{}")
                meta.update({"revoked": True, "revoked_at": now, "revoked_by": access.actor_id, "revocation_reason": reason})
                conn.execute(
                    "UPDATE evidences SET validation_state='revoked', metadata_json=?, updated_at=? WHERE id=?",
                    (json.dumps(meta, ensure_ascii=False), now, row["id"]),
                )
                revoked_evidence_ids.append(row["id"])
            run_rows = conn.execute(
                "SELECT id, body_json FROM cognition_runs WHERE bank_id=? AND id LIKE 'sn_%'",
                (bank,),
            ).fetchall()
            stale_run_ids = []
            for row in run_rows:
                receipt = json.loads(row["body_json"])
                if receipt.get("protocol") != PROTOCOL:
                    continue
                matched_ev = any(eid in revoked_evidence_ids for eid in (receipt.get("evidence_ids") or []))
                matched_vk = video_key is not None and receipt.get("video_key") == video_key
                if matched_ev or matched_vk:
                    receipt.update({"status": "STALE", "revoked": True, "revoked_at": now, "revoked_by": access.actor_id})
                    conn.execute("UPDATE cognition_runs SET body_json=? WHERE id=?", (json.dumps(receipt, ensure_ascii=False), row["id"]))
                    stale_run_ids.append(row["id"])
            record = {
                "protocol": "sensenow.revocation.v1",
                "id": rev_id,
                "bank_id": bank,
                "actor_id": access.actor_id,
                "root_source_id": root_source_id,
                "reason": reason,
                "revoked_evidence_ids": revoked_evidence_ids,
                "stale_run_ids": stale_run_ids,
                "revoked_at": now,
            }
            conn.execute(
                "INSERT INTO cognition_runs(id,bank_id,revision,idempotency_key,body_json,created_at) VALUES (?,?,1,?,?,?)",
                (rev_id, bank, "sensenow:rev:" + rev_id, json.dumps(record, ensure_ascii=False), now),
            )
        from cognitive_memory.evidence.derivation import DerivationStore
        derivations = DerivationStore(service.db)
        derivations.mark_stale_for_source(root_source_id, new_revision=f"revoked:{now}", reason=reason or "source_revoked", bank_id=bank)
        return {
            "ok": True,
            "revocation_id": rev_id,
            "bank_id": bank,
            "root_source_id": root_source_id,
            "revoked_count": len(revoked_evidence_ids),
            "stale_run_ids": stale_run_ids,
            "stale_propagated": True,
            "revoked_at": now,
        }

    @app.get(f"{pref}/cognition/sensenow/revocations")
    def pull_revocations(bank_id: str, since: str | None = None, access=Depends(make_access_dep(permission="memory.read", resource="cognition.sensenow.revocations"))):
        _require_agent_bank(access, bank_id)
        with service.db.exclusive() as conn:
            if since:
                rows = conn.execute(
                    "SELECT body_json, created_at FROM cognition_runs WHERE bank_id=? AND id LIKE 'snrev_%' AND created_at >= ? ORDER BY created_at ASC",
                    (bank_id, since),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT body_json, created_at FROM cognition_runs WHERE bank_id=? AND id LIKE 'snrev_%' ORDER BY created_at ASC",
                    (bank_id,),
                ).fetchall()
        revocations = [json.loads(r["body_json"]) for r in rows]
        seen_roots = []
        for item in revocations:
            root = item.get("root_source_id")
            if root and root not in seen_roots:
                seen_roots.append(root)
        return {"ok": True, "bank_id": bank_id, "revoked_root_source_ids": seen_roots, "revocations": revocations}

    @app.post(f"{pref}/cognition/sensenow/priors/query")
    def query_cognitive_priors(body: dict = Body(...), access=Depends(make_access_dep(permission="memory.read", resource="cognition.sensenow.priors"))):
        if not isinstance(body, dict) or set(body) - {"bank_id", "topic_hint", "keywords", "limit"}:
            fail("invalid_priors_query")
        bank = body.get("bank_id")
        _require_agent_bank(access, bank)
        topic_hint = str(body.get("topic_hint") or "").strip().lower()
        keywords = [str(k).strip().lower() for k in (body.get("keywords") or []) if isinstance(k, str) and k.strip()][:20]
        limit = body.get("limit", 20)
        if type(limit) is not int or not 1 <= limit <= 50:
            fail("invalid_limit")
        terms = [t for t in ([topic_hint] + keywords) if t]
        with service.db.exclusive() as conn:
            claim_rows = conn.execute(
                """
                SELECT id, surface, lifecycle, verification_status, scope_json
                FROM claims
                WHERE bank_id=? AND redirects_to IS NULL AND lifecycle NOT IN ('retracted','rejected','superseded')
                ORDER BY CASE WHEN verification_status='verified' THEN 0 ELSE 1 END, updated_at DESC
                LIMIT ?
                """,
                (bank, limit * 3),
            ).fetchall()
            evo_rows = conn.execute(
                "SELECT body_json FROM cognition_runs WHERE bank_id=? AND id LIKE 'snevo_%' ORDER BY created_at DESC LIMIT 20",
                (bank,),
            ).fetchall()
        known_claims = []
        active_task_keywords = []
        for row in claim_rows:
            surface = row["surface"] or ""
            lowered = surface.lower()
            if terms and not any(t in lowered for t in terms):
                continue
            known_claims.append({
                "claim_id": row["id"],
                "text": surface,
                "lifecycle": row["lifecycle"],
                "verification_status": row["verification_status"],
            })
            scope_obj = json.loads(row["scope_json"] or "{}")
            sc = scope_obj.get("scope")
            if isinstance(sc, str) and sc.strip() and sc not in active_task_keywords:
                active_task_keywords.append(sc.strip())
            if len(known_claims) >= limit:
                break
        entity_lexicon = []
        for row in evo_rows:
            evo = json.loads(row["body_json"])
            diff = evo.get("patch_diff") or {}
            for word in (diff.get("added_lexicon") or []):
                if isinstance(word, str) and word.strip() and word not in entity_lexicon:
                    entity_lexicon.append(word.strip())
                    if len(entity_lexicon) >= 40:
                        break
            if len(entity_lexicon) >= 40:
                break
        return {
            "ok": True,
            "bank_id": bank,
            "entity_lexicon": entity_lexicon,
            "active_task_keywords": active_task_keywords[:20],
            "known_claim_summaries": known_claims,
        }

    @app.post(f"{pref}/cognition/sensenow/evolution-events")
    def sync_evolution_event(request: Request, body: dict = Body(...), access=Depends(make_access_dep(permission="memory.write", resource="cognition.sensenow.evolution"))):
        allowed = {"bank_id", "event_id", "policy_version", "partition_scope", "event_type",
                   "trigger_decision_ids", "source_root_ids", "patch_diff", "reverted_rule_ids"}
        if not isinstance(body, dict) or set(body) - allowed:
            fail("invalid_evolution_event")
        bank = body.get("bank_id")
        _require_agent_bank(access, bank)
        for req_field in ("event_id", "policy_version", "partition_scope", "event_type"):
            val = body.get(req_field)
            if not isinstance(val, str) or not val.strip() or len(val) > 256:
                fail("invalid_" + req_field)
        if not isinstance(body.get("trigger_decision_ids"), list) or not isinstance(body.get("source_root_ids"), list) or not isinstance(body.get("patch_diff"), dict):
            fail("invalid_evolution_event_payload")
        body_hash = digest(body)
        idem_key = "sensenow:evo:" + digest([access.actor_id, body["event_id"]])
        now = datetime.now(timezone.utc).isoformat()
        episode_id = "snevo_" + uuid4().hex
        with service.db.transaction() as conn:
            access = resolve_access(request, permission="memory.write", resource="cognition.sensenow.evolution", allow_node=False)
            _require_agent_bank(access, bank)
            old = conn.execute("SELECT body_json FROM cognition_runs WHERE bank_id=? AND idempotency_key=?", (bank, idem_key)).fetchone()
            if old:
                receipt = json.loads(old[0])
                if receipt.get("payload_sha256") != body_hash:
                    fail("evolution_event_conflict", 409)
                return {**receipt, "idempotent": True}
            record = {
                "ok": True,
                "synced": True,
                "idempotent": False,
                "protocol": "sensenow.evolution.v1",
                "policy_episode_id": episode_id,
                "bank_id": bank,
                "actor_id": access.actor_id,
                "event_id": body["event_id"],
                "policy_version": body["policy_version"],
                "partition_scope": body["partition_scope"],
                "event_type": body["event_type"],
                "trigger_decision_ids": body["trigger_decision_ids"],
                "source_root_ids": body["source_root_ids"],
                "patch_diff": body["patch_diff"],
                "reverted_rule_ids": body.get("reverted_rule_ids") or [],
                "payload_sha256": body_hash,
                "auto_verified": False,
                "knowledge_activated": False,
                "recorded_at": now,
            }
            conn.execute(
                "INSERT INTO cognition_runs(id,bank_id,revision,idempotency_key,body_json,created_at) VALUES (?,?,1,?,?,?)",
                (episode_id, bank, idem_key, json.dumps(record, ensure_ascii=False), now),
            )
        return record
