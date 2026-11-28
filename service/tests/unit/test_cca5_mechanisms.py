from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from cognitive_memory.cognition.capability_trajectory import Attempt, TaskConditions, conditional_trajectory
from cognitive_memory.cognition.contextual_preferences import PreferenceRecord, project_preference
from cognitive_memory.cognition.profile_scope import ProfileScope
from cognitive_memory.identity.grants import AgentAccessError, authenticate_agent, issue_grant, register_agent, revoke_grant
from test_consolidation_round import service

AT = datetime(2026, 11, 28, tzinfo=timezone.utc)
EARLIER = AT-timedelta(days=1)
SCOPE = ProfileScope("person-a", "personal", (("task","coding"),))
OTHER = ProfileScope("person-a", "personal", (("task","meeting"),))
CONDITIONS = TaskConditions(SCOPE, "review", "checklist", "tool-v1", "unassisted", "rubric-v1")


def preference(rows, **kw):
    defaults = dict(scope=SCOPE,topic="presentation",as_of=AT,enabled=True,min_roots=2,scan_limit=30,
                    visible=lambda _: True,recheck=lambda: True)
    return project_preference(rows, **(defaults | kw))


def record(ref="a", *, value="concise", source="user_statement", supports=True, scope=SCOPE):
    return PreferenceRecord(ref,ref,scope,"presentation",value,source,supports,EARLIER)


def trajectory(rows, **kw):
    defaults = dict(conditions=CONDITIONS,as_of=AT,enabled=True,min_roots=2,scan_limit=30,
                    visible=lambda _: True,recheck=lambda: True,prior_alpha=1,prior_beta=1)
    return conditional_trajectory(rows, **(defaults | kw))


def attempt(ref="a", *, outcome="success", conditions=CONDITIONS):
    return Attempt(ref,ref,conditions,outcome,EARLIER,EARLIER,"execution",("e-"+ref,))


def test_preferences_coexist_in_scopes_without_fallback():
    coding, meeting = record(), record("b",scope=OTHER,value="detailed")
    assert preference([coding,meeting]).value=="concise"
    assert preference([coding,meeting],scope=OTHER).value=="detailed"
    assert preference([coding],scope=OTHER).status=="unknown"
    private = replace(coding,scope=replace(SCOPE,bank="private"),value="private")
    assert preference([private,meeting]).evidence==()


def test_user_correction_affects_current_only_and_cannot_resurrect_expired_original():
    original = record()
    correction = replace(record("b",value="detailed"),recorded_at=AT,replaces="a",
                         valid_until=AT+timedelta(days=2))
    assert preference([original,correction],as_of=EARLIER).value=="concise"
    assert preference([correction,original]).value=="detailed"
    assert preference([correction,original],as_of=correction.valid_until).status=="unknown"
    assert preference([original],withdrawn=frozenset({"b"}),superseded_refs=frozenset({"a"})).status=="unknown"
    assert preference([correction]) is None
    assert preference([correction,original],visible=lambda r:r.ref!="a") is None


def test_unconfirmed_inference_and_duplicate_sources_do_not_supply_support():
    first = record(source="observed_behavior")
    duplicate = replace(first,ref="copy")
    inferred = record("guess",source="inference")
    unknown = preference([first,duplicate,inferred])
    assert unknown.status=="unknown"
    assert unknown.evidence[0].conditional_frequency is None
    assert unknown.evidence[0].supporting_roots=={"a"}
    second = record("b",source="observed_behavior")
    assert preference([first,duplicate,second]).status=="hypothesis"
    counter = record("counter",source="observed_behavior",supports=False)
    conflict = preference([first,second,counter])
    assert conflict.status=="ambiguous" and conflict.evidence[0].counter_roots=={"counter"}
    assert conflict.evidence[0].conditional_frequency==pytest.approx(2/3)


def test_explicit_preference_keeps_opposing_behavior_and_parallel_declarations():
    rows = [record(),record("oppose",source="observed_behavior",supports=False),
            record("alternate",source="observed_behavior",value="detailed")]
    view = preference(rows)
    assert (view.status,view.value)==("declared","concise")
    assert view.competing_refs==("alternate","oppose")
    assert preference([*rows,record("c",value="detailed")]).status=="ambiguous"


def test_opt_out_does_not_iterate_sources_and_budget_failure_is_closed():
    def unwanted():
        raise AssertionError("disabled projection inspected data")
        yield
    assert preference(unwanted(),enabled=False) is None
    assert trajectory(unwanted(),enabled=False) is None
    assert preference([record(),record("b")],scan_limit=1) is None
    assert trajectory([attempt(),attempt("b")],scan_limit=1) is None
    assert preference([record()],withdrawn=frozenset({"a"})).evidence==()


def test_attempt_estimates_stay_with_exact_task_and_assistance():
    success = attempt()
    fail = attempt("b",outcome="failure")
    helped = replace(CONDITIONS,assistance="guided")
    other = replace(CONDITIONS,task_family="implementation")
    version = replace(CONDITIONS,tool_version="tool-v2")
    rows = [success, fail, attempt("c",conditions=helped), attempt("d",conditions=other),
            attempt("e",conditions=version)]
    result = trajectory(rows)
    assert [r.ref for r in result.attempts]==["a","b"]
    assert result.posterior.independent_groups==2 and result.posterior.probability==.5
    assert trajectory(rows,conditions=helped).posterior is None
    assert trajectory(rows,conditions=version).posterior is None
    assert trajectory([success,fail,attempt("f")]).posterior.probability==pytest.approx(.6)


def test_trajectory_retains_blockers_and_discards_unsupported_or_conflicting_labels():
    one = attempt()
    conflict = replace(one,ref="conflict",outcome="failure")
    blocked = replace(attempt("blocked",outcome="failure"),blockers=("tool_missing",))
    self_eval = replace(attempt("self"),source="self_eval")
    missing = replace(attempt("absent"),evidence_refs=())
    duplicate = replace(attempt("independent"),ref="summary")
    result = trajectory([one,conflict,blocked,self_eval,missing,duplicate,attempt("independent")])
    assert result.conflicting_origins=={"a"}
    assert set(result.excluded_refs)=={"a","conflict","blocked","self","absent"}
    assert len(result.attempts)==7 and result.posterior is None
    assert trajectory([duplicate,attempt("independent")],min_roots=1).posterior.independent_groups==1


def test_late_attempt_is_known_only_after_recording_and_windows_are_conditional():
    first = attempt()
    late = replace(attempt("late",outcome="failure"),recorded_at=AT+timedelta(days=1))
    assert len(trajectory([first,late]).attempts)==1
    assert trajectory([first,late],as_of=late.recorded_at).posterior.independent_groups==2
    assert trajectory([first,late],as_of=late.recorded_at,since=AT).attempts==()


@pytest.mark.parametrize("view",["preference","trajectory"])
def test_disclosure_rechecks_temporary_grant_after_authorized_read(service,view):
    db = service.db
    register_agent(db,agent_id="cca5-reader")
    token=issue_grant(db,"cca5-reader",permissions=["memory.read"],banks=["personal"])["agent_token"]
    original=authenticate_agent(db,"cca5-reader",token)
    def fresh():
        try:
            current=authenticate_agent(db,"cca5-reader",token)
        except AgentAccessError:
            return False
        return (current.id,current.revision)==(original.id,original.revision)
    def visible(item):
        revoke_grant(db,"cca5-reader")
        return True
    if view=="preference":
        assert preference([record()],visible=visible,recheck=fresh) is None
    else:
        assert trajectory([attempt()],visible=visible,recheck=fresh) is None
