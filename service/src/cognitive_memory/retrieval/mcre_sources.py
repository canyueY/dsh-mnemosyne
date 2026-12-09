"""Resolve original, currently usable observations through live Bank state."""
from dataclasses import dataclass
import json

from cognitive_memory.governance.access import AccessContext
from cognitive_memory.identity.grants import AgentAccessError, authenticate_agent, require_agent_access
from cognitive_memory.retrieval.dream_rules import SourceObservation, digest
from cognitive_memory.scenario.store import ScenarioStore


@dataclass(frozen=True)
class GroundedSource:
    observation: SourceObservation
    memory_id: str
    root_id: str
    revision: str
    source_locator: dict | None = None
    has_turn_position: bool = True
    source_speaker: str | None = None

    @property
    def speaker(self) -> str:
        return self.source_speaker or self.observation.role


def require_grant(db, agent_id, token, bank, permission, *, audit=True):
    if not agent_id or not token or not bank:
        raise AgentAccessError("explicit agent grant and Bank required", code="grant_denied")
    if not audit:
        grant = authenticate_agent(db, agent_id, token)
        if bank not in grant.banks or permission not in grant.permissions:
            raise AgentAccessError("Bank permission denied", code="grant_denied")
        return grant
    return require_agent_access(
        db, agent_id, token, permission=permission, bank=bank, resource="mcre_u2"
    )


def scenario_scope(db, grant, task_id, bank):
    scenario = ScenarioStore(db)
    ctx = scenario.get_task_context(task_id)
    access = AccessContext("agent", grant.agent_id, list(grant.banks), list(grant.permissions), grant.id)
    denial = scenario.bind_task_context(access, ctx)
    if denial or not ctx or bank not in (ctx.get("allowed_banks") or []):
        raise AgentAccessError("scenario scope unavailable", code="scenario_required")
    return scenario, ctx


def sources_for_bank(conn, bank, *, scope=None):
    rows = conn.execute(
        """
        SELECT m.id AS memory_id, m.version, o.id AS obs_id, o.content, o.source_kind,
               o.created_at, o.occurred_at, o.metadata_json, sn.id AS episode_id, sn.scope AS episode_scope
        FROM memories m
        JOIN json_each(m.source_ids_json) j
        JOIN observations o ON o.id=j.value
        LEFT JOIN sn_episode_items si ON si.observation_id=o.id
        LEFT JOIN sn_live_episodes sn ON sn.id=si.episode_id AND sn.bank_id=m.bank_id
        WHERE m.bank_id=? AND (
            (m.status='active' AND json_extract(o.metadata_json,'$.sensenow_episode') IS NULL)
            OR (m.status='candidate' AND sn.id IS NOT NULL
                AND json_extract(o.metadata_json,'$.epistemic')='machine_transcription'
                AND json_extract(o.metadata_json,'$.source_artifact_verified')=1
                AND json_extract(o.metadata_json,'$.source_ref.root_source_id')=sn.root_source_id)
          )
          AND (m.expires_at IS NULL OR julianday(m.expires_at)>julianday('now'))
          AND COALESCE(json_extract(o.metadata_json,'$.bank_id'),'personal')=m.bank_id
          AND o.content <> ''
          AND NOT EXISTS (
              SELECT 1 FROM source_revision_tombstones t WHERE t.bank_id=m.bank_id
                AND t.root_source_id IN (
                    o.id, 'mem:' || m.id,
                    COALESCE(json_extract(o.metadata_json,'$.source_ref.root_source_id'),o.id)
                )
          )
          AND NOT EXISTS (
              SELECT 1 FROM tms_beliefs b WHERE b.status='out' AND b.node_id IN (
                  o.id, m.id, 'mem:' || m.id,
                  COALESCE(json_extract(o.metadata_json,'$.source_ref.root_source_id'),o.id)
              )
          )
          AND NOT EXISTS (
              SELECT 1 FROM evidences e WHERE e.bank_id=m.bank_id
                AND (e.validation_state IN ('revoked','invalid') OR EXISTS (
                    SELECT 1 FROM tms_beliefs b WHERE b.node_id=e.id AND b.status='out'
                ))
                AND (e.legacy_memory_id=m.id OR e.source_ref=o.id OR
                    e.root_source_id=COALESCE(json_extract(o.metadata_json,'$.source_ref.root_source_id'),o.id))
          )
        ORDER BY o.created_at DESC, o.id, m.id
        """, (bank,)
    )
    result = {}
    episode_artifacts = set()
    for row in rows:
        oid, mid = row["obs_id"], row["memory_id"]
        if oid in result:
            continue
        if scope:
            scenario, ctx = scope
            if row["episode_id"] and row["episode_scope"] != ctx.get("scenario_id"):
                continue
            if {oid, mid}.intersection(ctx.get("memory_denylist") or ()):
                continue
            if not (scenario.object_in_scope(ctx, oid)[0] or scenario.object_in_scope(ctx, mid)[0]):
                continue
        meta = json.loads(row["metadata_json"])
        ref = meta.get("source_ref")
        root = str((ref if isinstance(ref, dict) else {}).get("root_source_id") or oid)
        session = str(meta.get("session_id") or oid)
        turn = meta.get("turn_index")
        role = meta.get("role")
        speaker = meta.get("speaker")
        if not isinstance(speaker, str) or not speaker:
            speaker = role if isinstance(role, str) and role else None
        locator = None
        if row["episode_id"]:
            if not scope:
                continue
            identity = (root, ref.get("source_id"), row["content"])
            if identity in episode_artifacts:
                continue
            episode_artifacts.add(identity)
            locator = {**ref, "source_artifact_verified": True, "origin_verified": False}
        source = SourceObservation(
            oid, bank, session, turn if type(turn) is int and turn >= 0 else 0,
            row["content"], row["occurred_at"] or row["created_at"],
            role if role in ("user", "assistant") else "recorded", frozenset({bank}), min_quote_length=5 if locator else 22,
        )
        result[oid] = GroundedSource(
            source, mid, root, digest(f"{source.version()}:{mid}:{row['version']}:{root}"), locator,
            has_turn_position=type(turn) is int and turn >= 0, source_speaker=speaker,
        )
    return result
