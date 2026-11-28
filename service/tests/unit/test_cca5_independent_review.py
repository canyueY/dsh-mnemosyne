from dataclasses import replace
from datetime import timedelta, timezone

import pytest

from test_cca5_mechanisms import AT, EARLIER, SCOPE, attempt, preference, record, trajectory


def test_governed_root_withdrawal_suppresses_all_copies_without_mutating_inputs():
    original = record()
    rows = [original, replace(original, ref="copy")]
    assert preference(rows, withdrawn_origins=frozenset({original.origin})).evidence == ()
    first = attempt()
    attempts = [first, replace(first, ref="copy")]
    assert trajectory(attempts, withdrawn_origins=frozenset({first.origin}), min_roots=1).attempts == ()
    assert len(attempts) == len(rows) == 2


def test_competing_correction_branches_stay_unresolved_in_any_order():
    old = record()
    left = replace(record("b", value="long"), recorded_at=AT, replaces=old.ref)
    right = replace(record("c", value="medium"), recorded_at=AT, replaces=old.ref)
    assert preference([old, left, right]) == preference([right, old, left])
    assert preference([old, left, right]).status == "ambiguous"
    foreign = replace(old, scope=replace(SCOPE, bank="different"))
    assert preference([foreign, left]) is None


def test_known_predecessor_suppression_survives_removed_correction_and_reference_reuse():
    old = record()
    assert preference([old], superseded_refs=frozenset({old.ref})).status == "unknown"
    correction = replace(record("new"), source="observed_behavior", recorded_at=AT, replaces=old.ref)
    assert preference([old, correction]) is None


def test_trajectory_history_filters_absolute_time_and_all_conditions():
    offset = timezone(timedelta(hours=8))
    late = replace(attempt("late"), recorded_at=(AT+timedelta(hours=1)).astimezone(offset))
    helper = replace(attempt("helper", outcome="failure"),
                     conditions=replace(late.conditions, assistance="guided"))
    assert trajectory([late, helper], min_roots=1).attempts == ()
    result = trajectory([late, helper], as_of=late.recorded_at, min_roots=1)
    assert tuple(one.ref for one in result.attempts) == ("late",)
    assert result.posterior.independent_groups == 1


def test_recheck_at_disclosure_and_conflicting_attempt_identity():
    answers = iter([True, False])
    assert preference([record()], recheck=lambda: next(answers)) is None
    answers = iter([True, False])
    assert trajectory([attempt()], recheck=lambda: next(answers)) is None
    with pytest.raises(ValueError, match="identity"):
        trajectory([attempt(), attempt(outcome="failure")])
