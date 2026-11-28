"""Replay authored synthetic CCA-5 cases against deliberately simple baselines."""
from collections import defaultdict
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from itertools import product
import json
from pathlib import Path
import sys

from cognitive_memory.cognition.affordance_projection import UseOccurrence, induce_affordances
from cognitive_memory.cognition.expression_policy import ContentState, presentation
from cognitive_memory.cognition.narrative_projection import Interpretation, NarrativeEpisode, project_narrative
from cognitive_memory.cognition.perspective_projection import MeaningRule, Position, compare_positions, translate_candidates
from cognitive_memory.cognition.profile_scope import ProfileScope


def allowed(*_):
    return True


def run():
    counts = defaultdict(lambda: dict(cases=0, projection_correct=0, baseline_correct=0))
    epoch = datetime(2025, 1, 1, tzinfo=timezone.utc)
    end = epoch + timedelta(days=1)

    def record(name, actual, baseline, expected):
        score = counts[name]
        score["cases"] += 1
        score["projection_correct"] += actual == expected
        score["baseline_correct"] += baseline == expected

    for distinct_roots, foreign_scope, permission, user_confirmed, matching, context_complete in product(
        (False, True), repeat=6
    ):
        scope = ProfileScope("synthetic-user", "synthetic-bank", (("workflow", "handoff"),))
        other = replace(scope, context=(("workflow", "meeting"),))
        first = UseOccurrence(scope, "use:1", "root:1", "item", "hold", "water", True, True)
        second = replace(first, ref="use:2", origin="root:2" if distinct_roots else first.origin,
                         scope=other if foreign_scope else scope)
        result = induce_affordances([first, second], scope=scope, min_roots=2, scan_limit=2,
                                    visible=allowed, recheck=allowed)
        record("affordance", bool(result), True, distinct_roots and not foreign_scope)

        ep1 = NarrativeEpisode(scope, "ep:1", epoch, epoch, ("obs:1",))
        ep2 = NarrativeEpisode(scope, "ep:2", end, end, ("obs:2",))
        episodes = [ep2, ep1] if foreign_scope else [ep1, ep2]
        counters = ("ep:2",) if distinct_roots else ()
        view = Interpretation(scope, "view", scope.subject, "user" if user_confirmed else "agent",
                              "synthetic explanation", "practice", end, ("ep:1",), counters, True)
        report = project_narrative(episodes, [view], scope=scope, as_of=end, scan_limit=3,
                                   visible=allowed, reference_visible=allowed, recheck=allowed, revision_links={})
        actual = (tuple(e.ref for e in report.episodes), report.interpretations[0].status,
                  report.interpretations[0].interpretation.counter_episodes)
        record("narrative", actual, (tuple(e.ref for e in episodes), "user_interpretation", ()),
               (("ep:1", "ep:2"), "user_interpretation" if user_confirmed else "candidate", counters))

        expression = "normal" if matching else "on_request"
        existence = "present" if distinct_roots else "withdrawn"
        recall = float(foreign_scope)
        state = ContentState("state", existence, None, recall, expression)
        resolution = presentation(state, requested=context_complete, authorized=lambda _: permission, recheck=allowed)
        record("expression", None if resolution is None else (resolution.state.existence, resolution.render),
               (existence, bool(recall)) if permission else None,
               (existence, existence == "present" and (matching or context_complete)) if permission else None)

        user = Position(scope, "user", "handoff", scope.subject, "user", "confirm", True, ("obs:u",), "a")
        agent = replace(user, ref="agent", actor="agent", role="agent", source_refs=("obs:a",),
                        agreement="a" if matching else "b")
        shared = compare_positions([user, agent], scope=scope, topic="handoff", agent="agent",
                                   visible=allowed, source_visible=allowed, recheck=allowed, scan_limit=2, revision_links={})
        record("shared_view", bool(shared.shared_understanding), True, matching)

        rule = MeaningRule(scope, "rule:1", "fine", "team-a", "team-b", "approval",
                           (("setting", "review"),), ("obs:r",))
        alternative = replace(rule, ref="rule:2", meaning="acknowledgement", context=(("setting", "handoff"),))
        given_setting = "handoff" if foreign_scope else "review"
        interpretation = translate_candidates(
            "fine", [rule, alternative], scope=scope, source_perspective="team-a", target_perspective="team-b",
            context={"setting": given_setting} if context_complete else {}, visible=allowed, source_visible=allowed, recheck=allowed, scan_limit=2,
        )
        actual = (interpretation.status, tuple(r.meaning for r in interpretation.candidates))
        record("translation", actual, ("hypothesis", ("approval",)),
               ("hypothesis", ("acknowledgement" if foreign_scope else "approval",)) if context_complete
               else ("clarify", ("approval", "acknowledgement")))

    return {
        "generator": "64 deterministic combinations of six binary variables, synthetic only",
        "statistical_claim": None,
        "baselines": {
            "affordance": "two rows pooled without deduplicating roots or matching contexts",
            "narrative": "input order, confirmation flag alone and no counterexamples",
            "expression": "authorized content expressed solely by nonzero recall score",
            "shared_view": "matching labels treated as agreement",
            "translation": "first-listed rule without context"
        },
        "outcomes": dict(counts),
    }


if __name__ == "__main__":
    receipt = run()
    Path(sys.argv[1]).write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if any(row["projection_correct"] != row["cases"] for row in receipt["outcomes"].values()):
        raise SystemExit("CCA-5 synthetic replay did not match the authored labels")
