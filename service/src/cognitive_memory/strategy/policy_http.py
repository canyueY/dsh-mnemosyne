"""Node-admin WP07 surface. Mutation routes are opt-in and never run on a scheduler."""
import sqlite3
from typing import Literal

from fastapi import Depends, HTTPException, Request
from pydantic import Field, StrictBool

from cognitive_memory.cognition import constrained_exploration as planning
from cognitive_memory.governance import http_write_permits as permits
from cognitive_memory.governance.access import make_access_dep
from cognitive_memory.governance.write_permits import PermitError
from cognitive_memory.strategy.policy_compiler import compile_policy
from cognitive_memory.strategy.policy_deployment import load, now, register_artifact, reminder_authorized, transition
from cognitive_memory.strategy.policy_ir import Bank, Closed, Identifier, PolicyArtifact, PolicyIR
from cognitive_memory.strategy.policy_reminders import check_reminder
from cognitive_memory.strategy.policy_verify import verify_policy
from cognitive_memory.strategy.work_experience import attribute, choose


class Confirm(Closed):
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    confirmed: StrictBool


class Execute(Confirm):
    conditions: list[Identifier] = Field(default_factory=list, max_length=32)
    choice_id: Identifier | None = None


class Reminder(Closed):
    bank_id: Bank
    cancel: StrictBool = False


class Choice(Closed):
    bank_id: Bank
    experiment: Identifier
    decision_key: Identifier
    weights: dict[Identifier, int] = Field(min_length=1, max_length=32)
    maturity_seconds: int = Field(ge=1, le=86400, strict=True)


class Credit(Closed):
    bank_id: Bank
    choice_id: Identifier


class CausalGraph(Closed):
    parents: dict[Identifier, frozenset[Identifier]] = Field(min_length=2, max_length=32)
    treatment: Identifier
    outcome: Identifier
    adjustment: frozenset[Identifier] = Field(default=frozenset(), max_length=32)
    observed: frozenset[Identifier] = Field(max_length=32)
    assumptions: tuple[Identifier, ...] = Field(max_length=16)
    support_refs: tuple[Identifier, ...] = Field(min_length=1, max_length=16)
    counter_refs: tuple[Identifier, ...] = Field(default=(), max_length=16)
    counterfactual_assumption: Identifier


class WorkEvaluation(Closed):
    bank_id: Bank
    artifact_id: Identifier
    experiment: Identifier
    target: dict[Identifier, float] = Field(min_length=1, max_length=32)
    graph: CausalGraph | None = None


class PlanOption(Closed):
    id: Identifier
    cost: int = Field(ge=0, le=1_000, strict=True)
    objectives: tuple[float, ...] = Field(min_length=1, max_length=8)
    requires: frozenset[Identifier] = Field(default=frozenset(), max_length=16)
    adds: frozenset[Identifier] = Field(default=frozenset(), max_length=16)
    removes: frozenset[Identifier] = Field(default=frozenset(), max_length=16)


class Signal(Closed):
    id: Identifier
    channel: Literal["novelty", "uncertainty"]
    boundary: Literal["thought", "experiment", "external"]
    cost: int = Field(ge=0, le=1_000, strict=True)
    utility_cost: float = Field(ge=0)
    risk: float = Field(ge=0)
    novelty: float = Field(ge=0)
    goal_relevance: float = Field(ge=0)
    posteriors: tuple[dict[Identifier, float], ...] = Field(max_length=16)
    signal_probabilities: tuple[float, ...] | None = Field(default=None, max_length=16)


class PlanPreview(Closed):
    artifact: PolicyArtifact
    state: frozenset[Identifier] = Field(max_length=32)
    obstacles: frozenset[Identifier] = Field(default=frozenset(), max_length=32)
    total_budget: int = Field(ge=0, le=1000, strict=True)
    spent: int = Field(default=0, ge=0, le=1000, strict=True)
    max_risk: float = Field(default=0, ge=0, le=1)
    options: tuple[PlanOption, ...] = Field(max_length=32)
    prior: dict[Identifier, float] = Field(default_factory=dict, max_length=32)
    opportunities: tuple[Signal, ...] = Field(default=(), max_length=32)
    already_considered: frozenset[Identifier] = Field(default=frozenset(), max_length=32)
    propose_obstacles: frozenset[Identifier] | None = Field(default=None, max_length=32)


def _plan_preview(body):
    verdict = verify_policy(body.artifact)
    if verdict["status"] != "verified_static":
        return verdict
    ir = body.artifact.body.ir
    approved_refs = {step.step_id for step in ir.steps}
    bounds = planning.ProblemSpec(ir.scope(), ir.goal, ir.subject, body.state, frozenset(ir.success_criteria),
                                   body.obstacles, frozenset(ir.hard_constraints), frozenset(approved_refs),
                                   body.total_budget)
    options = tuple(planning.Option(**item.model_dump()) for item in body.options)
    opportunities = tuple(planning.Opportunity(**item.model_dump()) for item in body.opportunities)
    permitted = approved_refs.__contains__
    recheck = lambda: now() < ir.valid_until
    if not 0 <= body.spent <= body.total_budget:
        raise ValueError("invalid_exploration_budget")
    from dataclasses import replace
    remaining = replace(bounds, budget=body.total_budget - body.spent)
    front = planning.pareto(remaining, options, permit=permitted, recheck=recheck)
    plan = planning.search_plan(remaining, options, max_expansions=128, permit=permitted, recheck=recheck)
    exploration = planning.preview_exploration_step(
        bounds, body.prior, options, opportunities, spent=body.spent, max_risk=body.max_risk,
        seen=body.already_considered, permit=permitted,
        may_explore=lambda ref, boundary: boundary == "thought" and ref in approved_refs,
        recheck=recheck,
    ) if opportunities else None
    reframe = planning.propose_reframe(bounds, obstacles=body.propose_obstacles, rationale="operator_review",
        authorized=lambda scope: scope == ir.scope(), recheck=recheck) if body.propose_obstacles is not None else None
    return {"status": "candidate", "plan": plan, "frontier": front, "exploration": exploration,
            "reframe": reframe, "execution_allowed": False}


def register_policy_routes(app, service, pref):
    admin_read = make_access_dep(permission="memory.read", resource="cognition.wp07")
    admin_write = make_access_dep(permission="memory.write", resource="cognition.wp07")
    base = f"{pref}/cognition/wp07"

    def require_admin(access, *, operation=False):
        if not access.is_node_admin:
            raise HTTPException(403, detail="node_admin_required")
        if operation and (not app.state.wp07_operations or service.db.startup_read_only):
            raise HTTPException(409, detail="wp07_operations_disabled")

    def checked(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except PermitError as exc:
            permits._reject(exc)
        except PermissionError as exc:
            raise HTTPException(403, detail="wp07_scope_denied") from exc
        except (OverflowError, ValueError) as exc:
            reason = str(exc)
            if not reason.isascii() or not reason.replace("_", "").isalnum():
                reason = "invalid_wp07_input"
            raise HTTPException(422, detail=reason) from exc

    @app.post(f"{base}/compile")
    def compile_ir(body: PolicyIR, access=Depends(admin_read)):
        require_admin(access)
        return {"status": "compiled", "artifact": checked(compile_policy, body), "execution_completed": False}

    @app.post(f"{base}/verify")
    def verify(body: PolicyArtifact, access=Depends(admin_read)):
        require_admin(access)
        return verify_policy(body)

    @app.post(f"{base}/register")
    def register(body: PolicyArtifact, access=Depends(admin_write)):
        require_admin(access, operation=True)
        return checked(register_artifact, service.db, body)

    @app.get(f"{base}/artifacts/{{artifact_id}}")
    def status(artifact_id: Identifier, access=Depends(admin_read)):
        require_admin(access)
        with service.db.exclusive() as conn:
            row, state, _ = checked(load, conn, artifact_id)
        return {"artifact_id": artifact_id, "version": row["revision"], **state}

    def apply(request, operation, artifact_id, body, access):
        require_admin(access, operation=True)
        permit = permits._token(request)
        authorization = permits._credentials(request, access)
        stamp = getattr(request.state, "u3_stamp", None)
        try:
            return checked(transition, service, authorization, permit, operation=operation,
                           ref=artifact_id, payload=body.model_dump(), request_id=stamp[0] if stamp else None)
        except sqlite3.Error as exc:
            raise HTTPException(503, detail={"code": "commit_unknown", "permit_id": permit.permit_id,
                                             "verify": "read_write_permit_receipt"}) from exc

    @app.post(f"{base}/artifacts/{{artifact_id}}/approve")
    def approve(artifact_id: Identifier, body: Confirm, request: Request, access=Depends(admin_write)):
        return apply(request, "policy.approve", artifact_id, body, access)

    @app.post(f"{base}/artifacts/{{artifact_id}}/deploy")
    def deploy(artifact_id: Identifier, body: Confirm, request: Request, access=Depends(admin_write)):
        return apply(request, "policy.deploy", artifact_id, body, access)

    @app.post(f"{base}/artifacts/{{artifact_id}}/execute")
    def execute(artifact_id: Identifier, body: Execute, request: Request, access=Depends(admin_write)):
        return apply(request, "policy.execute", artifact_id, body, access)

    @app.post(f"{base}/reminders/{{reminder_id}}/poll")
    def reminder(reminder_id: Identifier, body: Reminder, access=Depends(admin_write)):
        require_admin(access, operation=True)
        return checked(check_reminder, service.db, reminder_id, bank=body.bank_id, cancel=body.cancel,
                       at=now(), authorized=reminder_authorized)

    @app.post(f"{base}/work/choice")
    def work_choice(body: Choice, access=Depends(admin_write)):
        require_admin(access, operation=True)
        return checked(choose, service.db, bank=body.bank_id, experiment=body.experiment,
                       decision_key=body.decision_key, weights=body.weights, maturity_seconds=body.maturity_seconds)

    @app.post(f"{base}/work/credit")
    def work_credit(body: Credit, access=Depends(admin_write)):
        require_admin(access, operation=True)
        return checked(attribute, service.db, bank=body.bank_id, choice_id=body.choice_id)

    @app.post(f"{base}/work/offline")
    def work_offline(body: WorkEvaluation, access=Depends(admin_read)):
        from cognitive_memory.strategy.offline_eval import run_work_offline_eval
        require_admin(access)
        return checked(run_work_offline_eval, service.db, bank=body.bank_id, artifact_id=body.artifact_id,
                       experiment=body.experiment, target=body.target, as_of=now(),
                       graph=body.graph.model_dump() if body.graph else None)

    @app.post(f"{base}/planning/preview")
    def preview(body: PlanPreview, access=Depends(admin_read)):
        require_admin(access)
        return checked(_plan_preview, body)
