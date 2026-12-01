from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
from threading import Event

import pytest

from cognitive_memory.claims.temporal_projection import TimeInterval
from cognitive_memory.cognition.cca_shadow import ShadowSnapshot, compare_shadow
from cognitive_memory.retrieval.cca_hybrid import Candidate
from cognitive_memory.storage.db import Database
from test_cca9_rehearsal import DRILL


def test_cca9_snapshot_really_contains_uncheckpointed_wal(tmp_path):
    observe=DRILL["backup_rehearsal"]
    real=observe.__globals__["cmd_backup"]
    seen=[]
    def track(args):
        source=Path(args.data_dir)/"data"/"memory.db"
        with closing(sqlite3.connect(source.resolve().as_uri()+"?immutable=1",uri=True)) as c:
            present=c.execute("SELECT 1 FROM sqlite_master WHERE name='memories'").fetchone()
            assert not present or c.execute("SELECT count(*) FROM memories").fetchone()[0]==0
        with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True)) as c:
            assert c.execute("SELECT count(*) FROM memories").fetchone()[0]==1
        seen.append(True)
        return real(args)
    from unittest.mock import patch
    with patch.dict(observe.__globals__,{"cmd_backup":track}):
        result=observe(tmp_path)
    assert seen==[True] and result["fts_matches"]==1


def test_cca9_latched_canary_stop_suppresses_inflight_shadow_across_threads():
    canary=DRILL["Canary"]()
    assert canary.advance(5,previous_green=True)
    at=DRILL["AT"]
    scope=DRILL["SCOPE"]
    ready,resume=Event(),Event()
    snapshot=ShadowSnapshot(scope,"v1","v1",(Candidate("a","personal","synthetic",TimeInterval(at,open_end=True)),))
    def candidate(_):
        ready.set()
        assert resume.wait(5)
        return ["a"]
    with ThreadPoolExecutor(max_workers=1) as worker:
        future=worker.submit(compare_shadow,snapshot,scope=scope,at=at,
                             baseline_channels={"base":lambda _:["a"]},candidate_channels={"comparison":candidate},
                             current_revisions=lambda:None if canary.frozen else ("v1","v1"),
                             authorized=lambda _:True,preference_visible=lambda _:True,
                             limit=1,scan_budget=2,shadow_timeout_s=10,enabled=True)
        try:
            assert ready.wait(5)
            canary.halt()
        finally:
            resume.set()
        assert future.result(timeout=5) is None
    assert not canary.advance(5,previous_green=True)


def test_cca9_compensation_and_unknown_state_persist_after_reopen(tmp_path):
    rb=tmp_path/"rb"
    assert DRILL["batch_rehearsal"](rb)["restored"]==3
    with closing(Database(rb/"synthetic-batch"/"memory.db",startup_read_only=True)) as db:
        with db.exclusive() as conn:
            assert conn.execute("SELECT count(*) FROM memories WHERE status='candidate'").fetchone()[0]==4
            assert conn.execute("SELECT count(*) FROM memories WHERE version>1").fetchone()[0]==3
    lost=tmp_path/"lost"
    assert DRILL["reconcile_rehearsal"](lost)["retry_calls"]==0
    with closing(Database(lost/"synthetic-reconcile"/"memory.db",startup_read_only=True)) as db:
        with db.exclusive() as conn:
            assert conn.execute("SELECT validation_state FROM evidences").fetchone()[0]=="revoked"
