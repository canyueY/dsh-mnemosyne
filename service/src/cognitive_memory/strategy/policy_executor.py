"""Closed execution over the verified manifest, inside one SQLite transaction."""
from cognitive_memory.cognition.execution_receipts import ExecutionReceiptStore
from cognitive_memory.governance.write_permits import PermitError
from cognitive_memory.strategy.policy_compiler import canonical, digest, procedure_for
from cognitive_memory.strategy.policy_reminders import schedule
from cognitive_memory.strategy.policy_verify import verify_policy


def execute_effects(db, conn, artifact, ref, grant, conditions, request_id, *, at):
    ir = artifact.body.ir
    if verify_policy(artifact)["status"] != "verified_static":
        raise PermitError("artifact_integrity")
    procedure = procedure_for(ir, grant.revision)
    order = procedure.plan(procedure.key, at, frozenset(conditions), lambda: grant.is_active())
    if order != artifact.body.step_order:
        raise PermitError("procedure_conditions_unmet")
    steps = {step.step_id: step for step in ir.steps}
    effects = {effect.effect_id: effect for effect in artifact.body.effect_manifest}
    store = ExecutionReceiptStore(db)
    receipts = []
    for step_id in order:
        effect = steps[step_id].action
        if effect is None:
            continue
        if effects.get(effect.effect_id) != effect:
            raise PermitError("effect_manifest_mismatch")
        if effect.operation == "reminder.schedule":
            try:
                evidence = schedule(conn, ir, effect, artifact_id=ref, grant=grant, at=at)
            except ValueError as exc:
                raise PermitError("reminder_not_future") from exc
        elif effect.operation == "checkpoint.create":
            evidence = "wpcp_" + digest((ref, effect.target_id))
            conn.execute(
                """INSERT INTO cognition_runs(id,bank_id,parent_id,body_json,created_at)
                   VALUES(?,?,?,?,?)""",
                (evidence, ir.bank_id, ref, canonical({"format": "wp07.checkpoint.v1", "task_id": ir.task_id,
                                                        "target_id": effect.target_id}), at.isoformat()),
            )
        else:
            raise PermitError("effect_operation_denied")
        receipt = store.record_policy_effect(
            actor=grant.agent_id, bank_id=ir.bank_id, request_id=request_id,
            artifact_id=ref, effect_id=effect.effect_id, operation=effect.operation,
            evidence_id=evidence, observed_at=at.isoformat(),
        )
        receipts.append({"effect_id": effect.effect_id, "operation": effect.operation,
                         "receipt_id": receipt["proposal_id"], "evidence_id": evidence})
    return {"goal": ir.goal, "criteria": list(ir.success_criteria), "request_id": request_id, "effects": receipts,
            "outcome_scope": "manifest_effects_only"}
