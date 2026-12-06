"""Observation-linked CCP projections; all queries are scoped by domain and ProfileScope."""
import json
from dataclasses import dataclass

from cognitive_memory.cognition.expression_policy import RevisionRef, plan_removal
from cognitive_memory.cognition.profile_scope import ProfileScope
from cognitive_memory.domain.models import ObservationIn, SourceKind
from cognitive_memory.identity.grants import read_grant_on_connection
from cognitive_memory.storage.ids import new_id

LIMIT = 256


def scope_key(scope: ProfileScope) -> tuple[str, str, str]:
    return scope.bank, scope.subject, json.dumps(scope.context, ensure_ascii=False)


@dataclass(frozen=True)
class ProjectionScope:
    scope: ProfileScope
    domain: str

    @property
    def key(self):
        return (*scope_key(self.scope), self.domain)

    def rows(self, conn):
        rows = conn.execute(
            """SELECT r.*, EXISTS (
                   SELECT 1 FROM observations WHERE id=r.source_id
               ) AS source_present, EXISTS (
                   SELECT 1 FROM source_revision_tombstones
                   WHERE bank_id=r.bank_id AND root_source_id=r.source_id
               ) AS source_withdrawn
               FROM ccp_records r
               WHERE bank_id=? AND subject=? AND context_json=? AND domain=?
               LIMIT ?""", (*self.key, LIMIT + 1),
        ).fetchall()
        if len(rows) > LIMIT:
            raise ValueError("projection_budget_exceeded")
        return {r["id"]: r for r in rows}


class ProjectionSnapshot:
    def __init__(self, conn, scope: ProjectionScope):
        self.conn = conn
        self.scope = scope
        self.rows = scope.rows(conn)
        self.parents = {ref: tuple(json.loads(row["dependencies_json"])) for ref, row in self.rows.items()}
        self.grants = {}
        self.live = {}

    def is_live(self, ref):
        if ref not in self.live:
            row = self.rows.get(ref)
            active = bool(row and row["source_present"] and not row["source_withdrawn"])
            if active and row["grant_id"]:
                grant_id = row["grant_id"]
                if grant_id not in self.grants:
                    self.grants[grant_id] = read_grant_on_connection(self.conn, grant_id)
                grant = self.grants[grant_id]
                active = bool(grant and grant.is_active() and grant.revision == row["grant_revision"])
            self.live[ref] = False  # a corrupt cycle fails closed
            self.live[ref] = active and all(self.is_live(dep) for dep in self.parents[ref])
        return self.live[ref]

    def removal(self, ref, recheck):
        bank = self.scope.scope.bank
        revision = str(len(self.rows))  # append-only dependency graph under the caller's transaction
        return plan_removal(
            RevisionRef(bank, ref, 1), readable=lambda node: node.ref in self.rows,
            may_propose_removal=lambda node: node.ref in self.rows,
            direct_dependents=lambda node: (
                RevisionRef(bank, item, 1) for item, parents in self.parents.items() if node.ref in parents
            ),
            recheck=recheck, graph_revision=lambda: revision, node_limit=LIMIT, edge_limit=LIMIT * 8,
        )


def record_projection(service, conn, *, snapshot, access, grant, event_id, kind, payload, recorded_at,
                      dependencies=()):
    previous = next((r for r in snapshot.rows.values()
                     if r["actor_id"] == access.actor_id and r["event_id"] == event_id), None)
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    deps = json.dumps(list(dependencies))
    if previous is not None:
        if (previous["kind"], previous["payload_json"], previous["dependencies_json"]) != (kind, encoded, deps):
            raise ValueError("event_conflict")
        if not snapshot.is_live(previous["id"]):
            raise ValueError("source_unavailable")
        return previous["id"], previous["source_id"]
    if len(snapshot.rows) >= LIMIT:
        raise ValueError("projection_budget_exceeded")
    if not all(snapshot.is_live(dep) for dep in dependencies):
        raise ValueError("source_unavailable")
    scope = snapshot.scope.scope
    # This receipt is searchable as a generic Observation. Profile content stays in the CCP projection.
    observation = service.capture_observation(ObservationIn(
        source_kind=SourceKind.SYSTEM, content="CCP scoped projection receipt",
        producer="mnemosyne.ccp", subject_id=scope.subject,
        agent_id=access.actor_id if not access.is_node_admin else None,
        metadata={"bank_id": scope.bank},
    ))
    ref = new_id("ccp")
    conn.execute(
        """INSERT INTO ccp_records
           (id,bank_id,subject,context_json,domain,kind,actor_id,event_id,grant_id,grant_revision,
            source_id,payload_json,dependencies_json,recorded_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (ref, *snapshot.scope.key, kind, access.actor_id, event_id, grant.id if grant else None,
         grant.revision if grant else None, observation.id, encoded, deps, recorded_at.isoformat()),
    )
    return ref, observation.id
