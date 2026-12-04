from contextlib import closing

from cognitive_memory.bootstrap import build_context
from cognitive_memory.domain.models import ObservationIn
from cognitive_memory.identity.grants import issue_grant, register_agent, revoke_grant
from cognitive_memory.retrieval.dream_idle import IdleDreamConfig, IdleDreamScheduler
from cognitive_memory.scenario.store import ScenarioStore
from cognitive_memory.storage.db import Database


def test_idle_dream_schedule_is_opt_in_fenced_and_deduplicated(tmp_path, monkeypatch):
    monkeypatch.delenv("MNEMOSYNE_DREAM_IDLE", raising=False)
    ctx = build_context(data_dir=str(tmp_path), token="fixture")
    assert ctx.runtime._idle_dream is None
    with closing(ctx.db):
        agent = "idle-fixture"
        register_agent(ctx.db, agent_id=agent)
        token = issue_grant(ctx.db, agent, permissions=["memory.read", "memory.write"], banks=["personal"])
        monkeypatch.setenv("TEST_DREAM_TOKEN", token["agent_token"])
        store = ScenarioStore(ctx.db)
        sid = store.create_scenario(name="idle-fixture",owner=agent,status="active")["scenario"]["id"]
        task = store.create_task_context(principal=agent,scenario_id=sid,allowed_banks=["personal"])["task_context"]["id"]

        def capture(line):
            obs = ctx.service.capture_observation(ObservationIn(source_kind="dialog",content=line))
            store.add_membership(sid,obs.id,object_kind="Observation",status="confirmed")

        capture("I recorded 19 orchids during the March catalog session.")
        config = IdleDreamConfig(agent, "personal", task, "TEST_DREAM_TOKEN", 10, 5)
        scheduler = IdleDreamScheduler(ctx.db, config, 0)
        assert scheduler.tick(5,busy=False) is None
        assert scheduler.tick(11,busy=True) is None
        assert scheduler.tick(20,busy=False) is None
        assert scheduler.tick(21,busy=False)["cards_created"] == 1
        with closing(Database(ctx.db.path)) as peer:
            second = IdleDreamScheduler(peer, config, 0)
            assert second.tick(22,busy=False)["skipped"] == "unchanged"
        capture("I recorded 20 orchids during a separate catalog session.")
        changed = scheduler.tick(26,busy=False)
        assert changed["llm_calls"] == 0 and changed["cards_created"] >= 1
        revoke_grant(ctx.db,agent,reason="fixture")
        assert scheduler.tick(31,busy=False)["skipped"] == "revoked"
        assert ctx.db.connect().execute("SELECT count(*) FROM dream_runs").fetchone()[0] == 2
