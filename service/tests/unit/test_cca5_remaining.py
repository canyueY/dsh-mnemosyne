from dataclasses import replace
from datetime import timedelta
from itertools import product

from cognitive_memory.cognition.affordance_projection import UseOccurrence, induce_affordances
from cognitive_memory.cognition.expression_policy import ContentState, RevisionRef, plan_removal, presentation
from cognitive_memory.cognition.narrative_projection import Interpretation, NarrativeEpisode, project_narrative
from cognitive_memory.cognition.perspective_projection import (
    MeaningRule, Position, compare_positions, translate_candidates,
)

from test_cca5_mechanisms import AT, EARLIER, SCOPE


def allow(*_):
    return True


def changing_grant():
    calls = iter((True, False))
    return lambda: next(calls)


def afford(rows, **kwargs):
    options = dict(scope=SCOPE, min_roots=2, scan_limit=20, visible=allow, recheck=allow)
    return induce_affordances(rows, **(options | kwargs))


def narrate(events, views, **kwargs):
    options = dict(scope=SCOPE, as_of=AT, scan_limit=20, visible=allow,
                   reference_visible=allow, recheck=allow, revision_links={})
    return project_narrative(events, views, **(options | kwargs))


def compare(rows, **kwargs):
    options = dict(scope=SCOPE, topic="handoff", agent="agent", visible=allow, source_visible=allow,
                   recheck=allow, scan_limit=20, revision_links={})
    return compare_positions(rows, **(options | kwargs))


def translate(rows, **kwargs):
    options = dict(scope=SCOPE, source_perspective="team-a", target_perspective="team-b",
                   context={}, visible=allow, source_visible=allow, recheck=allow, scan_limit=20)
    return translate_candidates("good", rows, **(options | kwargs))


def test_affordances_isolate_same_object_uses_and_independent_support():
    first = UseOccurrence(SCOPE, "a", "root-a", "cup", "hold", "water", True, True)
    second = replace(first, ref="b", origin="root-b")
    counter = replace(first, ref="counter", origin="root-c", supports=False)
    alternate = replace(first, ref="alternate", action="stamp", outcome="circle")
    foreign = replace(first, ref="foreign", scope=replace(SCOPE, context=(("room", "different"),)))
    rows = [first, second, counter, alternate, foreign, replace(first, ref="copy"),
            replace(first, ref="guess", origin="guess", observed=False)]
    (result,) = afford(rows)
    assert result.kind == "hypothesis"
    assert result.support_roots == {"root-a", "root-b"} and result.counter_roots == {"root-c"}
    assert result.source_refs == ("a", "b", "copy", "counter")
    assert afford([first, replace(first, ref="copy"), alternate, foreign]) == ()
    assert afford(rows + [replace(counter, ref="same-root", origin="root-a")]) == ()
    assert {x.action for x in afford(rows + [replace(alternate, ref="alt-2", origin="root-b")])} == {"hold", "stamp"}


def test_affordance_conflicting_reference_budget_and_revocation():
    first = UseOccurrence(SCOPE, "a", "root-a", "cup", "hold", "water", True, True)
    assert afford([first, replace(first, outcome="sand")]) is None
    assert afford([first, first], scan_limit=1) is None
    assert afford([first], recheck=changing_grant()) is None


def test_narrative_as_of_order_provenance_confirmation_and_counterexample():
    first = NarrativeEpisode(SCOPE, "earlier", EARLIER, EARLIER, ("obs-a",))
    later = replace(first, ref="later", occurred_at=AT, recorded_at=AT, observation_refs=("obs-b",))
    unknown = replace(first, ref="unknown-time", occurred_at=None)
    stated = Interpretation(SCOPE, "stated", SCOPE.subject, "user", "trying", "goal", EARLIER,
                            ("earlier",), confirmed=True)
    revised = replace(stated, ref="revision", text="changing direction", recorded_at=AT,
                      counter_episodes=("later",), supersedes="stated")
    agent = replace(stated, ref="agent", source="agent")
    past = narrate([later, first, unknown], [revised, agent, stated], as_of=EARLIER)
    assert tuple(x.ref for x in past.episodes) == ("earlier", "unknown-time")
    assert past.episodes[1].occurred_at is None
    assert [x.status for x in past.interpretations] == ["candidate", "user_interpretation"]
    present = narrate([later, first, unknown], [revised, agent, stated])
    assert tuple(x.ref for x in present.episodes) == ("earlier", "later", "unknown-time")
    assert [x.status for x in present.interpretations] == ["candidate", "superseded", "user_interpretation"]
    assert present.interpretations[-1].interpretation.counter_episodes == ("later",)
    assert narrate([first, later], [stated, revised], reference_visible=lambda ref: ref != "obs-b") is None
    assert narrate([first], [stated], recheck=changing_grant()) is None


def test_narrative_fork_retained_and_backdated_interpretation_rejected():
    episode = NarrativeEpisode(SCOPE, "ep", EARLIER, EARLIER, ("obs",))
    original = Interpretation(SCOPE, "old", SCOPE.subject, "user", "before", "goal", EARLIER, ("ep",), confirmed=True)
    left = replace(original, ref="left", supersedes="old", recorded_at=AT)
    right = replace(left, ref="right", text="different")
    assert narrate([episode], [left, original, right]).unresolved_revisions == ("old",)
    assert narrate([episode], [original, replace(left, actor="stranger")]) is None
    assert narrate([replace(episode, recorded_at=AT)], [original]) is None
    assert narrate([replace(episode, occurred_at=AT + timedelta(days=1))], []) is None


def test_expression_axes_remain_independent_and_authorization_rechecked():
    for existence, expression, requested, access_score in product(
        ("present", "withdrawn", "deleted", "unknown"), ("normal", "on_request", "withhold"),
        (True, False), (0.0, 1.0, None),
    ):
        state = ContentState("ref", existence, None, access_score, expression)
        result = presentation(state, requested=requested, authorized=allow, recheck=allow)
        assert result.state == state
        assert result.render == (existence == "present" and expression in (
            ("normal", "on_request") if requested else ("normal",)
        ))
    granted = changing_grant()
    assert presentation(state, requested=True, authorized=lambda _: granted(), recheck=allow) is None


def test_removal_plan_is_revision_pinned_bounded_and_all_or_nothing():
    root, child, leaf = (RevisionRef("personal", ref, 1) for ref in ("source", "child", "leaf"))
    graph = {root: (leaf, child), child: (leaf,), leaf: (root,)}
    options = dict(readable=allow, may_propose_removal=allow, direct_dependents=graph.get, recheck=allow,
                   node_limit=3, edge_limit=4, graph_revision=lambda: "r1")
    result = plan_removal(root, **options)
    assert result.impacted == (child, leaf) and result.requires_governance
    for override in [
        dict(edge_limit=3), dict(node_limit=2), dict(readable=lambda ref: ref != child),
        dict(direct_dependents=lambda ref: graph.get(ref) if ref != child else None),
        dict(direct_dependents=lambda _: (root, replace(root, revision=2))),
        dict(may_propose_removal=lambda _: False), dict(recheck=changing_grant()),
    ]:
        assert plan_removal(root, **(options | override)) is None
    assert graph[root] == (leaf, child)


def test_shared_understanding_requires_matching_confirmation_and_keeps_dissent():
    user = Position(SCOPE, "u", "handoff", SCOPE.subject, "user", "review now", True, ("obs-u",), "agreement")
    agent = replace(user, ref="a", actor="agent", role="agent", source_refs=("obs-a",))
    independent = replace(user, ref="external", actor="auditor", role="external", supports=False)
    assert compare([user, replace(agent, agreement="different")]).shared_understanding == ()
    agreeing = compare([user, independent, agent])
    assert agreeing.shared_understanding == (("review now", "agreement"),)
    assert agreeing.external_evidence == (independent,)
    dissent = replace(user, ref="dissent", supports=False, agreement=None)
    disputed = compare([user, dissent, independent, agent])
    assert disputed.shared_understanding == () and disputed.unresolved_meanings == ("review now",)
    assert disputed.user_beliefs == (dissent, user) and disputed.agent_assessments == (agent,)
    assert compare([user, replace(agent, actor="impostor")]) is None
    assert compare([user, replace(agent, role="external")]) is None
    assert compare([user, agent], recheck=changing_grant()) is None


def test_translation_preserves_original_and_requests_clarification_for_ambiguity():
    literal = MeaningRule(SCOPE, "a", "good", "team-a", "team-b", "confirmed", (("setting", "approval"),), ("obs-a",))
    contextual = replace(literal, ref="b", meaning="heard only", context=(("setting", "ack"),), source_refs=("obs-b",))
    foreign = replace(literal, ref="foreign", meaning="forbidden", scope=replace(SCOPE, bank="foreign"))
    rows = [literal, contextual, foreign]
    pending = translate(rows)
    assert pending.status == "clarify" and pending.candidates == (literal, contextual)
    result = translate(rows, context={"setting": "ack"})
    assert result.status == "hypothesis" and result.candidates == (contextual,)
    assert (result.original, result.source_perspective, result.target_perspective) == ("good", "team-a", "team-b")
    assert translate(rows, context={"setting": "unknown"}).status == "unknown"
    assert translate([literal, replace(literal, context=(("setting", "approval"), ("setting", "ack")))]) is None
    assert translate(rows, recheck=changing_grant()) is None


def test_shared_understanding_retains_user_correction_and_blocks_revision_forks():
    first = Position(SCOPE, "u", "handoff", SCOPE.subject, "user", "now", True, ("obs-u",), "initial")
    agent = replace(first, ref="a", actor="agent", role="agent", source_refs=("obs-a",))
    corrected = replace(first, ref="u2", meaning="tomorrow", agreement="corrected", revision=2, supersedes="u")
    agent2 = replace(corrected, ref="a2", actor="agent", role="agent", supersedes="a")
    report = compare([first, agent, corrected, agent2])
    assert report.shared_understanding == (("tomorrow", "corrected"),)
    assert report.user_beliefs == (first, corrected) and report.superseded_refs == ("a", "u")
    assert report.unresolved_meanings == ()
    assert compare([first, agent, agent2, replace(corrected, supersedes="a")]) is None
    fork = replace(corrected, ref="u3", meaning="next week")
    report = compare([first, agent, corrected, agent2, fork])
    assert report.shared_understanding == () and report.unresolved_meanings == ("next week", "now", "tomorrow")


def test_review_root_withdrawal_and_mid_projection_source_revocation():
    first = UseOccurrence(SCOPE, "a", "root-a", "cup", "hold", "water", True, True)
    copy = replace(first, ref="copy")
    second = replace(first, ref="b", origin="root-b")
    assert afford([first, copy, second], withdrawn_origins=frozenset({"root-a"})) == ()
    row = Position(SCOPE, "u", "handoff", SCOPE.subject, "user", "review", True, ("obs",))
    rule = MeaningRule(SCOPE, "r", "good", "team-a", "team-b", "confirmed", (), ("obs",))
    for project, item in [(compare, row), (translate, rule)]:
        grant = changing_grant()
        assert project([item], source_visible=lambda _: grant()) is None
        assert project([item], source_visible=lambda _: False) is None


def test_review_deletion_rejects_changed_topology_and_mid_scan_revocation():
    root = RevisionRef("personal", "target", 1)
    child = RevisionRef("shared", "child", 1)
    graph = {root: (child,), child: ()}
    version = iter(("r1", "r2"))
    params = dict(readable=allow, may_propose_removal=allow, direct_dependents=graph.get, recheck=allow,
                  node_limit=2, edge_limit=1, graph_revision=lambda: next(version))
    assert plan_removal(root, **params) is None
    accessed = []
    def readable(ref):
        accessed.append(ref)
        return ref != child or accessed.count(child) == 1
    assert plan_removal(root, **(params | dict(readable=readable, graph_revision=lambda: "r1"))) is None
    assert plan_removal(root, **(params | dict(graph_revision=lambda: "r1"))).graph_revision == "r1"


def test_review_narrative_descendants_and_hidden_fork():
    episode = NarrativeEpisode(SCOPE, "ep", EARLIER, EARLIER, ("obs",))
    old = Interpretation(SCOPE, "old", SCOPE.subject, "user", "before", "goal", EARLIER, ("ep",), confirmed=True)
    branch = replace(old, ref="left", supersedes="old", recorded_at=AT-timedelta(seconds=1))
    other = replace(branch, ref="right", text="alternate")
    leaf = replace(branch, ref="leaf", supersedes="left", recorded_at=AT)
    rows = [old, branch, other, leaf]
    actual = narrate([episode], rows)
    assert {x.interpretation.ref for x in actual.interpretations if x.status == "conflicted"} == {"leaf", "right"}
    assert narrate([episode], rows, visible=lambda x: x.ref != "right",
                   revision_links={"old": frozenset({"left", "right"})}) is None


def test_review_shared_consensus_cannot_bypass_fork_with_new_meaning():
    old = Position(SCOPE, "u", "handoff", SCOPE.subject, "user", "now", True, ("obs-u",), "1")
    left = replace(old, ref="l", supersedes="u", revision=2, meaning="later")
    right = replace(left, ref="r", meaning="unknown")
    leaf = replace(left, ref="leaf", supersedes="l", revision=3, meaning="next week", agreement="2")
    agent = replace(leaf, ref="a", actor="agent", role="agent", supersedes=None)
    rows = [old, left, right, leaf, agent]
    result = compare(rows)
    assert result.shared_understanding == () and "next week" in result.unresolved_meanings
    assert compare(rows, visible=lambda x: x.ref != "r",
                   revision_links={"u": frozenset({"l", "r"})}) is None
