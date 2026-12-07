"""N3 endpoints using authorized observations and a disposable Bank."""
from copy import deepcopy
from hashlib import sha256

import pytest

from cognitive_memory.domain.models import MemoryProposeIn, MemoryStatus, ObservationIn, SourceKind
from cognitive_memory.identity.grants import revoke_grant
from cognitive_memory.scenario.store import ScenarioStore
from test_wp06_ccp import NODE, PCD as CCP_PCD, WCD as CCP_WCD, count, environment, grant, post

WCD = CCP_WCD | {"scope": CCP_WCD["scope"] | {"bank_id": "projects"}}
PCD = CCP_PCD | {"scope": CCP_PCD["scope"] | {"bank_id": "personal"}}

GREEN = "n3/greenlane/check"
RECALL = "n3/recall/recognition"
PROBLEM = "n3/problem/heuristics"
TEXT = "🧪审议：只接受双人复核，不得绕过门禁。后续复查。"
CUES = {"scene": "release-review", "entities": ["reviewer-1"], "roles": ["owner"],
        "encoding_context": "whiteboard", "event_at": "2026-11-04T10:00:00Z"}


def capture(service, text=TEXT, *, routed=WCD, **metadata):
    scope = routed["scope"]
    obs = service.capture_observation(ObservationIn(
        source_kind=SourceKind.SYSTEM, producer="test", subject_id=scope["subject"], content=text,
        metadata={"bank_id": scope["bank_id"], "n3_scope": scope, "n3_clues": CUES} | metadata,
    ))
    memory = service.propose_memory(MemoryProposeIn(
        content="Index card", source_ids=[obs.id], bank_id=scope["bank_id"], status=MemoryStatus.ACTIVE,
    ))
    return obs.id, memory.id


def recognition(**options):
    return WCD | {"query": "nonexistent search terms", "clues": {
        "time_start": "2026-11-04T09:00:00Z", "time_end": "2026-11-04T11:00:00Z",
        "scene": CUES["scene"], "entities": CUES["entities"],
    }} | options


def task_reader(service, refs):
    _, headers = grant(service, "n3-reader", [WCD], write=False)
    store = ScenarioStore(service.db)
    scenario = store.create_scenario(name="N3 fixture", owner="n3-reader", status="active")["scenario"]["id"]
    for ref in refs:
        store.add_membership(scenario, ref, object_kind="Memory", status="confirmed")
    task = store.create_task_context(principal="n3-reader", scenario_id=scenario,
                                     allowed_banks=[WCD["scope"]["bank_id"]])["task_context"]["id"]
    return headers, task


def test_greenlane_priority_exact_unicode_offsets_and_rejected_paraphrase(environment):
    service, client, _ = environment
    ordinary, _ = capture(service, "Ordinary context occupies the remaining budget.")
    observation, _ = capture(service, event_weight=0.95, greenlane_spans=[[4, 19]])
    request = WCD | {"source_refs": [ordinary, observation], "char_budget": 15}
    good = post(client, GREEN, request)
    assert good["can_compile"] and good["required_chars"] == 15
    assert good["quotes"] == [{"source_ref": observation, "source_sha256": sha256(TEXT.encode()).hexdigest(),
                               "char_start": 4, "char_end": 19, "text": TEXT[4:19], "greenlane_protected": True}]
    bad = post(client, GREEN, request | {"replacements": [
        {"source_ref": observation, "char_start": 4, "char_end": 19, "text": "可由单人批准"},
    ]})
    assert bad["status"] == "replacement_rejected" and not bad["can_compile"]
    assert bad["quotes"] == good["quotes"]
    with service.db.exclusive() as conn:
        original = conn.execute("SELECT content FROM observations WHERE id=?", (observation,)).fetchone()
    assert original[0] == TEXT


@pytest.mark.parametrize("flag", [{"greenlane_protected": True}, {"key_decision": True}, {"event_weight": .8}])
def test_budget_never_weakens_greenlane(environment, flag):
    service, client, _ = environment
    ref, _ = capture(service, **flag)
    result = post(client, GREEN, WCD | {"source_refs": [ref], "char_budget": len(TEXT) - 1})
    assert result["status"] == "protected_budget_exceeded"
    assert result["required_chars"] == len(TEXT) and result["quotes"] == [] and not result["can_compile"]


def test_greenlane_refuses_invalid_stored_offset(environment):
    service, client, _ = environment
    ref, _ = capture(service, greenlane_protected=True, greenlane_spans=[[1, 999]])
    assert post(client, GREEN, WCD | {"source_refs": [ref], "char_budget": 500},
                status=422)["detail"]["code"] == "invalid_quote_offsets"


def test_recognition_uses_independent_dimensions_when_primary_misses(environment):
    service, client, _ = environment
    ref, mem = capture(service)
    capture(service, "Only one clue matches", n3_clues={"scene": CUES["scene"]})
    headers, task = task_reader(service, [mem])
    result = post(client, RECALL, recognition(task_context_id=task), headers)
    assert result["route"] == "recognition" and result["primary_hit_count"] == 0
    assert len(result["cards"]) == 1
    assert result["cards"][0]["source_ref"] == ref
    assert result["cards"][0]["matched_cues"] == ["time", "scene", "entities"]
    assert result["cards"][0]["quote"]["text"] == TEXT
    assert result["cards"][0]["requires_confirmation"] and not result["execution_allowed"]
    missing_task = post(client, RECALL, recognition(), headers, 403)
    assert missing_task["detail"]["code"] == "scenario_scope_denied"


def test_primary_outranks_recognition_and_matches_chinese(environment):
    service, client, _ = environment
    primary, _ = capture(service)
    capture(service, "Only auxiliary matches")
    result = post(client, RECALL, recognition(query="双人复核"))
    assert result["route"] == "primary" and result["primary_hit_count"] == 1
    assert [row["source_ref"] for row in result["cards"]] == [primary]


@pytest.mark.parametrize("hidden", ["withdrawn", "withhold", "cross-bank", "cross-context", "grant"])
def test_sources_fail_closed_without_ref_or_quote_leaks(environment, hidden):
    service, client, _ = environment
    routed = deepcopy(PCD if hidden == "cross-bank" else WCD)
    if hidden == "cross-context":
        routed["scope"]["context"]["mode"] = "other"
    ref, mem = capture(service, routed=routed, greenlane_protected=True,
                       expression="withhold" if hidden == "withhold" else "normal")
    headers, task = task_reader(service, [mem])
    if hidden == "withdrawn":
        with service.db.transaction() as conn:
            conn.execute("""INSERT INTO source_revision_tombstones
                         (bank_id,root_source_id,content_hash,reason,actor,created_at)
                         VALUES (?,?, '', 'fixture', 'test', '2026-12-01T00:00:00Z')""",
                         (WCD["scope"]["bank_id"], ref))
    if hidden == "grant":
        revoke_grant(service.db, "n3-reader")
    result = post(client, RECALL, recognition(task_context_id=task), headers, 403 if hidden == "grant" else 200)
    if hidden != "grant":
        assert result["cards"] == []
    assert ref not in str(result) and TEXT not in str(result)
    result = post(client, GREEN, WCD | {"task_context_id": task, "source_refs": [ref], "char_budget": 200},
                  headers, 403 if hidden == "grant" else 404)
    assert ref not in str(result) and TEXT not in str(result)


def problem():
    return WCD | {
        "goal": "Ship an approved release", "owner": WCD["scope"]["subject"],
        "role": "release-coordinator", "situation": "Review slots are contested",
        "participants": [{"participant": "release-owner", "role": "owner", "decision_scope": "review slots"}],
        "nodes": [{"id": "review-slot", "blocked": True}, {"id": "prepare-rubric", "cost": 1},
                  {"id": "inventory", "cost": 3}, {"id": "approved", "requires": ["review-slot", "prepare-rubric", "inventory"]}],
        "current_state": ["dual-review"], "success_criteria": ["approved"], "hard_constraints": ["dual-review"],
        "authority": ["prepare-rubric", "inventory"], "budget": 3, "deadlock": True,
        "reframe": {"obstacle": "review-slot", "reinterpretation": "shared-review",
                    "perspective": "competition_to_cooperation"},
    }


def test_complete_problem_preview_preserves_goal_authority_and_claims(environment):
    service, client, _ = environment
    ref, _ = capture(service)
    body = problem() | {"analogy": {"version": "v1", "source_refs": [ref],
        "required_structure": ["shared-queue"], "target_structure": ["shared-queue"],
        "causal_preconditions": ["dual-review"]}}
    before = {table: count(service, table) for table in ("claims", "observations", "memories")}
    result = post(client, PROBLEM, body)
    assert result["kind"] == "hypothesis" and result["origin_verified"] is result["execution_allowed"] is False
    assert result["definition_1"]["root_blockers"] == ["review-slot"]
    assert result["definition_1"]["impact_chain"] == [{"obstacle": "review-slot", "affected": ["approved"]}]
    assert result["definition_2"]["decision_participants"] == body["participants"]
    assert result["heuristics"]["decompose"]["smallest_feasible_step"] == "prepare-rubric"
    assert result["heuristics"]["analogy"]["status"] == "candidate"
    assert set(result["heuristics"]["backward_chaining"]["required_before_goal"]) == {
        "review-slot", "prepare-rubric", "inventory",
    }
    proposal = result["problem_redefinition"]
    assert proposal["original_goal"] == body["goal"] and proposal["requires_owner_decision"]
    assert proposal["hard_constraints"] == ["dual-review"] and not proposal["execution_allowed"]
    assert {table: count(service, table) for table in before} == before


def test_labeled_deadlock_generates_reframe_without_caller_proposal(environment):
    _, client, _ = environment
    body = problem()
    body.pop("reframe")
    body["nodes"][0]["framing"] = "competition"
    reply = post(client, PROBLEM, body)
    assert reply["problem_redefinition"]["original_goal"] == body["goal"]
    assert reply["problem_redefinition"]["proposed_obstacles"] == ["cooperation:review-slot"]


@pytest.mark.parametrize(("change", "expected"), [
    ({"owner": "unrelated-person"}, "explicit original goal, success conditions, owner and budget required"),
    ({"success_criteria": ["missing"]}, "invalid_problem_nodes"),
    ({"nodes": [{"id": "approved", "requires": ["approved"]}]}, "cyclic_prerequisites"),
    ({"current_state": []}, "explicit original goal, success conditions, owner and budget required"),
])
def test_invalid_problem_structure_is_rejected(environment, change, expected):
    _, client, _ = environment
    assert post(client, PROBLEM, problem() | change, NODE, 422)["detail"]["code"] == expected
