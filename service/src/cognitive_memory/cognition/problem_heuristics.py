"""Read-only P10 problem definition and heuristic candidates."""
from graphlib import CycleError, TopologicalSorter

from cognitive_memory.cognition.constrained_exploration import ProblemSpec, TransferRule, assess_transfer, propose_reframe

_REFRAMES = {
    "competition_to_cooperation": "Evaluate a cooperative role against the same success criteria.",
    "constraint_to_differentiation": "Evaluate a differentiating option within the same hard constraints.",
}
_FRAMING = {"competition": ("competition_to_cooperation", "cooperation"),
            "constraint": ("constraint_to_differentiation", "differentiation")}


def analyze_problem(scope, body, *, source_visible, recheck):
    nodes = {node.id: node for node in body.nodes}
    if len(nodes) != len(body.nodes) or not body.success_criteria <= nodes.keys():
        raise ValueError("invalid_problem_nodes")
    graph = {node.id: node.requires for node in body.nodes}
    if any(not deps <= nodes.keys() for deps in graph.values()):
        raise ValueError("unknown_prerequisite")
    try:
        order = tuple(TopologicalSorter({ref: sorted(graph[ref]) for ref in sorted(graph)}).static_order())
    except CycleError as exc:
        raise ValueError("cyclic_prerequisites") from exc
    blocked = frozenset(node.id for node in body.nodes if node.blocked)
    spec = ProblemSpec(scope, body.goal, body.owner, body.current_state,
                       body.success_criteria, blocked, body.hard_constraints, body.authority, body.budget)

    def ancestors(refs):
        pending = list(refs)
        visited = set()
        while pending:
            ref = pending.pop()
            if ref not in visited:
                visited.add(ref)
                pending.extend(graph[ref])
        return visited

    closure = ancestors(spec.success_criteria)
    candidates = sorted((nodes[ref] for ref in closure - blocked - spec.current_state
                         if graph[ref] <= spec.current_state and nodes[ref].cost <= spec.budget
                         and ref in spec.authority), key=lambda item: (item.cost, item.id))
    relevant_blockers = blocked & closure
    roots = sorted(ref for ref in relevant_blockers if not ancestors(graph[ref]) & relevant_blockers)
    impacts = [{"obstacle": ref, "affected": sorted(desc for desc in closure if ref in ancestors(graph[desc]))}
               for ref in sorted(relevant_blockers)]
    analogy = {"status": "insufficient", "checks": ["structure", "causal_preconditions", "negative_transfer"]}
    if body.analogy:
        item = body.analogy
        rule = TransferRule(item.version, scope, item.source_refs, item.required_structure,
                            item.causal_preconditions, item.known_failures)
        result = assess_transfer(rule, scope, structure=item.target_structure,
                                 causal_preconditions=spec.current_state, active_failures=blocked,
                                 source_visible=source_visible, may_transfer=lambda a, b: a == b == scope,
                                 recheck=recheck)
        if result:
            analogy = {"status": result, "source_refs": item.source_refs,
                       "shared_structure": sorted(item.required_structure & item.target_structure)}

    reframe = None
    if body.deadlock:
        change = body.reframe
        if change:
            obstacle, meaning, perspective = change.obstacle, change.reinterpretation, change.perspective
        else:
            obstacle = next((ref for ref in roots if nodes[ref].framing), None)
            if obstacle:
                perspective, label = _FRAMING[nodes[obstacle].framing]
                meaning = f"{label}:{obstacle}"
        if obstacle:
            if obstacle not in relevant_blockers or meaning in nodes.keys() | spec.current_state:
                raise ValueError("invalid_reframe_obstacle")
            reframe = propose_reframe(
                spec, obstacles=(blocked - {obstacle}) | {meaning},
                rationale=_REFRAMES[perspective], authorized=lambda candidate: candidate == scope,
                recheck=recheck,
            )
    return {
        "definition_1": {"goal": spec.goal, "root_blockers": roots, "impact_chain": impacts},
        "definition_2": {"owner": spec.owner, "role": body.role, "situation": body.situation,
                         "decision_participants": [participant.model_dump() for participant in body.participants]},
        "heuristics": {
            "decompose": {"substeps": [ref for ref in order if ref in closure - spec.current_state],
                          "smallest_feasible_step": candidates[0].id if candidates else None},
            "analogy": analogy,
            "backward_chaining": {"success_criteria": sorted(spec.success_criteria),
                                  "required_before_goal": [ref for ref in reversed(order)
                                                           if ref in closure - spec.success_criteria - spec.current_state]},
        },
        "problem_redefinition": {
            "original_goal": reframe.original.goal, "owner": reframe.original.owner,
            "success_criteria": sorted(reframe.original.success_criteria),
            "hard_constraints": sorted(reframe.original.hard_constraints),
            "proposed_obstacles": sorted(reframe.proposed_obstacles), "rationale": reframe.rationale,
            "requires_owner_decision": reframe.requires_owner_decision,
            "kind": "hypothesis", "origin_verified": False, "execution_allowed": False,
        } if reframe else None,
    }
