"""Pure compiler. Neither this module nor the verifier opens a Bank."""
from datetime import timedelta
from hashlib import sha256
import json

from cognitive_memory.strategy.policy_ir import ArtifactBody, PolicyArtifact, PolicyIR
from cognitive_memory.strategy.procedure import Procedure, ProcedureKey, Step

_FORMAT = {"dsh": "dsh.policy-review.v1", "desktop": "desktop.policy-review.v1"}


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(value):
    return sha256(canonical(value).encode("utf-8")).hexdigest()


def procedure_for(ir, grant_revision=0):
    key = ProcedureKey(ir.subject, ir.bank_id, grant_revision, ir.host, ir.policy_version,
                       ir.policy_id, ir.schema_version, tuple(f"{k}:{v}" for k, v in ir.scope().context))
    return Procedure(key, tuple(Step(step.step_id, step.needs, step.conditions) for step in ir.steps), ir.valid_until)


def compile_policy(ir: PolicyIR) -> PolicyArtifact:
    procedure = procedure_for(ir)
    conditions = frozenset(condition for step in ir.steps for condition in step.conditions)
    order = procedure.plan(procedure.key, ir.valid_until - timedelta(microseconds=1), conditions, lambda: True)
    body = ArtifactBody(host_format=_FORMAT[ir.host], ir=ir, step_order=order, effect_manifest=ir.effect_manifest)
    return PolicyArtifact(body=body, sha256=digest(body.model_dump(mode="json")))
