"""Bank-backed Sense Now captures, review holds, and scoped media excerpts."""
import base64
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import io
import json
import re
import unicodedata
from uuid import uuid4
import wave

from cognitive_memory.domain.models import ObservationIn, SourceKind
from cognitive_memory.ingestion import ingest_observation
from cognitive_memory.identity.grants import read_grant_on_connection
from cognitive_memory.perception.sensenow_artifacts import crop_box, digest, fail, validate
from cognitive_memory.perception.sensenow_conflict import (
    ConflictFunnelConfig,
    evaluate_non_numeric_conflict,
    rank_topk_candidates,
)
from cognitive_memory.retrieval.mcre_sources import require_grant, scenario_scope

_NUMERIC = re.compile(r"([^\W\d_][\w -]{0,39})\s*[:=]\s*(-?\d{1,12}(?:\.\d{1,6})?)(?:\s*([^\W\d_]+|[%°]))?", re.UNICODE)


def numeric_field(text):
    match = _NUMERIC.fullmatch(unicodedata.normalize("NFKC", text).strip())
    if not match:
        return None
    field, value, unit = match.groups()
    return (" ".join(field.casefold().split()), (unit or "").casefold()), Decimal(value)


def authorize(db, caller, bank, scope_id, permission):
    if not all(isinstance(value, str) and 1 <= len(value) <= 256 for value in (bank, scope_id, *caller)):
        fail("explicit_scope_required", 403)
    agent, token, task = caller
    grant = require_grant(db, agent, token, bank, permission)
    with db.exclusive() as conn:
        current = read_grant_on_connection(conn, grant.id)
        if current is None or not current.is_active() or current.revision != grant.revision:
            fail("grant_revision_changed", 403)
    scenario, ctx = scenario_scope(db, grant, task, bank)
    home = scenario.get_scenario(scope_id) if ctx.get("scenario_id") == scope_id else None
    if not home or home.get("status") != "active" or (ctx["allowed_scopes"] and scope_id not in ctx["allowed_scopes"]):
        fail("scenario_required", 403)
    if permission == "memory.write" and (
        "memory.read" not in grant.permissions or home.get("owner") != agent
    ):
        fail("sense_now_write_scope_denied", 403)
    return grant, scenario, ctx


def _record_conflict_governance_case(conn, episode_id, claim_row, conflict_item):
    """Best-effort write of a ConflictGovernance pending_review case without mutating the Claim."""
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='conflict_cases'"
    ).fetchone()
    if not exists:
        return
    cid = claim_row["id"]
    case_id = f"cf_sn_{hashlib.sha256(f'{episode_id}:{cid}'.encode()).hexdigest()[:12]}"
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    kind = str(conflict_item.get("governance_kind") or conflict_item.get("conflict_type") or "semantic")
    priority = "high" if kind in {"polarity", "semantic", "nli_contradiction"} else "normal"
    snapshot = {
        "source": "sense-now",
        "episode_id": episode_id,
        "claim_id": claim_row["id"],
        "claim_version": claim_row["version"],
        "previous_surface": claim_row["surface"],
        "conflict": conflict_item,
        "origin_verified": False,
        "claim_confidence_delta": 0,
    }
    conn.execute(
        """
        INSERT OR IGNORE INTO conflict_cases(
          id, relation_id, from_id, to_id, kind, status, priority,
          snapshot_json, created_at, updated_at
        ) VALUES (?, 0, ?, ?, ?, 'pending_review', ?, ?, ?, ?)
        """,
        (
            case_id,
            episode_id,
            claim_row["id"],
            kind,
            priority,
            json.dumps(snapshot, ensure_ascii=False),
            now,
            now,
        ),
    )


def _review(conn, episode_id, bank, items, scenario, ctx, *, conflict_config: ConflictFunnelConfig | None = None):
    observed = {}
    non_numeric_screen: list[tuple[str, str]] = []
    non_numeric_audio: list[tuple[str, str]] = []
    for item in items:
        modality = item["kind"]
        if modality == "asr":
            texts = [segment["text"] for segment in item["provenance"]["episode_segments"]]
        elif modality in {"ocr", "uia"}:
            texts = item["text"].splitlines()
        else:
            continue
        for text in texts:
            clean = text.strip()
            if not clean:
                continue
            value = numeric_field(clean)
            if value:
                key, number = value
                observed.setdefault(key, {}).setdefault("audio" if modality == "asr" else "screen", set()).add(
                    (number, item["id"])
                )
            elif modality == "asr":
                non_numeric_audio.append((clean, item["id"]))
            else:
                non_numeric_screen.append((clean, item["id"]))

    conflicts = []
    for (field, unit), modalities in observed.items():
        screen, audio = modalities.get("screen", ()), modalities.get("audio", ())
        for lhs, screen_id in sorted(screen):
            for rhs, audio_id in sorted(audio):
                if lhs != rhs:
                    conflicts.append({"kind": "audio_screen", "status": "NeedsReview", "verified": False,
                        "origin_verified": False, "claim_confidence_delta": 0, "detection_tier": "numeric",
                        "field": field, "unit": unit, "screen": str(lhs), "audio": str(rhs),
                        "screen_id": screen_id, "audio_id": audio_id})
                if len(conflicts) >= 64:
                    break
            if len(conflicts) >= 64:
                break
        if len(conflicts) >= 64:
            break

    cfg = conflict_config or ConflictFunnelConfig()
    # Non-numeric cross-modal (audio vs screen) conflict check via 3-tier funnel
    for screen_text, screen_id in non_numeric_screen:
        if len(conflicts) >= 64:
            break
        for audio_text, audio_id in non_numeric_audio:
            verdict = evaluate_non_numeric_conflict(screen_text, audio_text, config=cfg)
            if verdict["conflict"]:
                conflicts.append({
                    "kind": "audio_screen",
                    "status": "NeedsReview",
                    "verified": False,
                    "origin_verified": False,
                    "claim_confidence_delta": 0,
                    "detection_tier": verdict["tier"],
                    "conflict_type": verdict.get("conflict_type", "semantic"),
                    "governance_kind": verdict.get("governance_kind", "semantic"),
                    "screen": screen_text,
                    "audio": audio_text,
                    "screen_id": screen_id,
                    "audio_id": audio_id,
                    "elapsed_ms": verdict["elapsed_ms"],
                })
                if len(conflicts) >= 64:
                    break

    if not observed and not non_numeric_screen and not non_numeric_audio:
        return conflicts

    # Explicitly time-bounded historical Claims cannot be compared to a media-relative timestamp.
    # Only overlapping scenario membership (or an explicit allowlist) qualifies.
    rows = conn.execute("""
        SELECT id, version, surface FROM claims
        WHERE bank_id=? AND lifecycle='verified' AND redirects_to IS NULL
          AND validity_from IS NULL AND validity_to IS NULL
        ORDER BY id
    """, (bank,)).fetchall()
    scoped_rows = [row for row in rows if scenario.object_in_scope(ctx, row["id"])[0]]
    held_claims: set[str] = set()

    # 1. Numeric historical claim conflicts
    if observed:
        for row in scoped_rows:
            value = numeric_field(row["surface"])
            if not value or value[0] not in observed:
                continue
            key, previous = value
            modalities = observed[key]
            changed = {kind: sorted((str(number), eid) for number, eid in samples if number != previous)
                       for kind, samples in modalities.items()}
            changed = {kind: samples for kind, samples in changed.items() if samples}
            if not changed:
                continue
            item = {"kind": "historical_claim", "status": "NeedsReview", "verified": False,
                    "origin_verified": False, "claim_confidence_delta": 0, "detection_tier": "numeric",
                    "claim_id": row["id"], "claim_version": row["version"], "field": key[0], "unit": key[1],
                    "previous": str(previous), "reported": changed}
            conn.execute("INSERT INTO sn_review_holds VALUES(?,?,?,?)",
                         (episode_id, row["id"], row["version"], json.dumps(item, ensure_ascii=False)))
            _record_conflict_governance_case(conn, episode_id, row, item)
            held_claims.add(row["id"])
            if len(conflicts) < 128:
                conflicts.append(item)

    # 2. Non-numeric historical claim conflicts via 3-tier funnel (Top-K lexical prefilter)
    non_numeric_obs = [("screen", t, eid) for t, eid in non_numeric_screen] + [
        ("audio", t, eid) for t, eid in non_numeric_audio
    ]
    if non_numeric_obs and scoped_rows:
        candidate_claims = [
            {"id": r["id"], "version": r["version"], "surface": r["surface"], "_row": r}
            for r in scoped_rows
            if r["id"] not in held_claims and numeric_field(r["surface"]) is None
        ]
        by_claim: dict[str, dict] = {}
        for mod, obs_text, obs_id in non_numeric_obs:
            for cand in rank_topk_candidates(obs_text, candidate_claims, top_k=max(1, cfg.nli_top_k)):
                verdict = evaluate_non_numeric_conflict(cand["surface"], obs_text, config=cfg)
                if not verdict["conflict"]:
                    continue
                entry = by_claim.setdefault(
                    cand["id"],
                    {
                        "row": cand["_row"],
                        "verdict": verdict,
                        "reported": {},
                    },
                )
                entry["reported"].setdefault(mod, []).append([obs_text, obs_id])

        for claim_id, pack in by_claim.items():
            row = pack["row"]
            verdict = pack["verdict"]
            item = {
                "kind": "historical_claim",
                "status": "NeedsReview",
                "verified": False,
                "origin_verified": False,
                "claim_confidence_delta": 0,
                "detection_tier": verdict["tier"],
                "conflict_type": verdict.get("conflict_type", "semantic"),
                "governance_kind": verdict.get("governance_kind", "semantic"),
                "claim_id": row["id"],
                "claim_version": row["version"],
                "previous": row["surface"],
                "reported": pack["reported"],
                "elapsed_ms": verdict["elapsed_ms"],
            }
            if "nli_scores" in verdict:
                item["nli_scores"] = verdict["nli_scores"]
            conn.execute(
                "INSERT INTO sn_review_holds VALUES(?,?,?,?)",
                (episode_id, row["id"], row["version"], json.dumps(item, ensure_ascii=False)),
            )
            _record_conflict_governance_case(conn, episode_id, row, item)
            held_claims.add(claim_id)
            if len(conflicts) < 128:
                conflicts.append(item)

    return conflicts


def capture_episode(service, caller, body):
    with service.db.transaction() as conn:
        bank, scope_id = body.get("bank_id"), body.get("scope")
        grant, scenario, ctx = authorize(service.db, caller, bank, scope_id, "memory.write")
        items = validate(body)
        payload_hash = digest(body)
        root = "sense-now:" + body["video_key"]
        episode_key = body["episode"]["episodeId"]
        if conn.execute("SELECT 1 FROM source_revision_tombstones WHERE bank_id=? AND root_source_id=?",
                        (bank, root)).fetchone():
            fail("capture_source_withdrawn", 409)
        prior = conn.execute("""
            SELECT receipt_json, payload_hash, state FROM sn_episodes
            WHERE bank_id=? AND scope=? AND grant_id=? AND (request_key=? OR episode_key=?)
        """, (bank, scope_id, grant.id, body["idempotency_key"], episode_key)).fetchone()
        if prior is not None:
            if prior["payload_hash"] != payload_hash or prior["state"] != "ACTIVE":
                fail("capture_version_conflict", 409)
            return {**json.loads(prior["receipt_json"]), "idempotent": True}
        run = "sn_" + uuid4().hex
        conn.execute("""
            INSERT INTO sn_episodes
                (id,root_source_id,bank_id,scope,grant_id,grant_revision,task_context_id,episode_key,request_key,payload_hash,receipt_json)
            VALUES (?,?,?,?,?,?,?,?,?,?,'{}')
        """, (run, root, bank, scope_id, grant.id, grant.revision, caller[2], episode_key, body["idempotency_key"], payload_hash))
        observation_ids = []
        for index, item in enumerate(items):
            text = item.get("text")
            if item["kind"] == "asr":
                # Only text inside this episode is a retrieval source.
                text = "\n".join(segment["text"] for segment in item["provenance"]["episode_segments"])
            content = text or f"Sense Now {item['kind']} {item['ref']}"
            meta = {"bank_id": bank, "scope": scope_id, "sensenow_episode": run, "session_id": root,
                    "turn_index": body["episode"]["startMs"] // 4000 * 8 + index, "epistemic": "machine_transcription" if text else "source_material",
                    "origin_verified": False, "event_time": None, "status": "NeedsReview",
                    "source_artifact_verified": item["kind"] in {"uia", "ocr", "asr"} or item["index_hash_verified"],
                    "source_ref": {"source_id": item["ref"], "root_source_id": root, "revision": body["index_version"],
                                   "locator": {"start_ms": item["start_ms"], "end_ms": item["end_ms"]}}}
            obs = ingest_observation(service, ObservationIn(
                source_kind=SourceKind.VIDEO_OBSERVATION, content=content, producer="sense-now",
                agent_id=grant.agent_id, correlation_id=run, data_ref=item["ref"], metadata=meta,
            ))
            outcome = scenario.add_membership(scope_id, obs.id, object_kind="Observation", source="sense-now", status="confirmed")
            if not outcome["ok"]:
                fail("episode_scope_changed", 409)
            observation_ids.append(obs.id)
            conn.execute("INSERT INTO sn_episode_items VALUES(?,?,?,?)", (run, item["id"], obs.id,
                         json.dumps(item, ensure_ascii=False, allow_nan=False)))
        conflicts = _review(conn, run, bank, items, scenario, ctx)
        result = {"ok": True, "saved": True, "idempotent": False, "run_id": run, "episode_id": episode_key,
                  "bank_id": bank, "scope": scope_id, "actor_id": grant.agent_id, "root_source_id": root,
                  "payload_sha256": payload_hash, "observation_ids": observation_ids,
                  "evidence_ids": [i["id"] for i in items], "conflicts": conflicts, "status": "NeedsReview",
                  "origin_verified": False, "auto_verified": False, "knowledge_activated": False}
        conn.execute("UPDATE sn_episodes SET receipt_json=? WHERE id=?", (json.dumps(result, ensure_ascii=False), run))
        return result


def read_episode(service, caller, *, bank_id, scope, run_id, item_id=None, anchor_index=None):
    with service.db.transaction() as conn:
        _, scenario, ctx = authorize(service.db, caller, bank_id, scope, "memory.read")
        episode = conn.execute("SELECT receipt_json FROM sn_live_episodes WHERE id=? AND bank_id=? AND scope=?",
                               (run_id, bank_id, scope)).fetchone()
        if episode is None:
            fail("episode_unavailable", 404)
        rows = conn.execute("SELECT item_id, observation_id, body_json FROM sn_episode_items WHERE episode_id=?",
                            (run_id,)).fetchall()
        if not rows or any(not scenario.object_in_scope(ctx, r["observation_id"])[0] for r in rows):
            fail("episode_unavailable", 404)
        if item_id is None:
            receipt = json.loads(episode["receipt_json"])
            # A second task may have narrower Claim visibility than the writer.
            receipt["conflicts"] = [entry for entry in receipt["conflicts"] if entry["kind"] != "historical_claim"
                                    or scenario.object_in_scope(ctx, entry["claim_id"])[0]]
            receipt["anchors"] = [_anchor_summary(json.loads(row["body_json"])) for row in rows]
            return receipt
        if type(anchor_index) is not int or anchor_index < 0:
            fail("explicit_anchor_required")
        items = {row["item_id"]: json.loads(row["body_json"]) for row in rows}
        return media_excerpt(items, item_id, anchor_index)


def _anchor_summary(item):
    provenance = item["provenance"]
    data = {key: item[key] for key in ("id", "kind", "ref", "start_ms", "end_ms", "sha256")}
    if item["kind"] == "ocr":
        data["regions"] = provenance["regions"]
    elif item["kind"] == "uia":
        data["controls"] = provenance.get("controls", [])
        data["offset_encoding"] = "utf16"
    elif item["kind"] == "asr":
        data["segments"] = provenance["episode_segments"]
    data["content_encoding"] = "source" if item["kind"] in {"frame", "audio"} else "recognition"
    return data


def media_excerpt(items, item_id, anchor_index):
    item = items.get(item_id)
    if not item or item["kind"] not in {"ocr", "asr"}:
        fail("anchor_unavailable", 404)
    p = item["provenance"]
    source = items[p["derived_from"][0]]
    binary = base64.b64decode(source["content_base64"], validate=True)
    if hashlib.sha256(binary).hexdigest() != source["sha256"]:
        fail("source_hash_mismatch", 409)
    if item["kind"] == "ocr":
        from PIL import Image

        anchors = p.get("regions", [])
        if anchor_index >= len(anchors):
            fail("anchor_unavailable", 404)
        with Image.open(io.BytesIO(binary)) as image:
            box = crop_box(anchors[anchor_index], image.size)
            out = io.BytesIO()
            image.crop(box).save(out, format="PNG")
        locator, media_type = {"bbox": box}, "image/png"
    else:
        anchors = p["episode_segments"]
        if anchor_index >= len(anchors):
            fail("anchor_unavailable", 404)
        segment = anchors[anchor_index]
        start = segment["startMs"] - source["start_ms"]
        end = segment["endMs"] - source["start_ms"]
        out, locator = wav_excerpt(binary, start, end)
        media_type = "audio/wav"
    data = out.getvalue()
    return {"source_id": source["id"], "source_sha256": source["sha256"], "origin_verified": False,
            "source_artifact_verified": True, "locator": locator, "media_type": media_type,
            "content_base64": base64.b64encode(data).decode(), "sha256": hashlib.sha256(data).hexdigest()}


def wav_excerpt(binary, start_ms, end_ms):
    with wave.open(io.BytesIO(binary), "rb") as wav:
        rate = wav.getframerate()
        first, last = start_ms * rate // 1000, (end_ms * rate + 999) // 1000
        if not 0 <= first < last <= wav.getnframes():
            fail("invalid_wav_anchor")
        wav.setpos(first)
        samples = wav.readframes(last - first)
        out = io.BytesIO()
        with wave.open(out, "wb") as clip:
            clip.setnchannels(wav.getnchannels())
            clip.setsampwidth(wav.getsampwidth())
            clip.setframerate(rate)
            clip.writeframes(samples)
    return out, {"startMs": start_ms, "endMs": end_ms, "firstSample": first, "endSample": last,
                 "sampleRate": rate}
