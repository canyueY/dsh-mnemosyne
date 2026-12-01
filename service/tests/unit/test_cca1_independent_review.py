"""Independent CCA-1 regression using an actual temporary Bank and process loss."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone, tzinfo
import os
import subprocess
import sys
from threading import Event

import pytest

from cognitive_memory.claims.temporal_projection import ClaimVersionRef, TimeInterval, project_claim_versions
from cognitive_memory.evidence.lineage import LineageNode, LineageRef, independent_origins
from cognitive_memory.identity.grants import AgentAccessError, authenticate_agent, issue_grant, register_agent, revoke_grant
from cognitive_memory.storage.db import Database
from cognitive_memory.strategy.watermarks import ConsumerWatermarkStore
from test_consolidation_round import service


@pytest.mark.parametrize("projection", ["lineage", "temporal"])
def test_revoke_between_authorized_read_and_disclosure(service, projection):
    db = service.db
    register_agent(db, agent_id="review-reader")
    token = issue_grant(db, "review-reader", permissions=["memory.read"], banks=["personal"])["agent_token"]
    before = authenticate_agent(db, "review-reader", token)
    touched, released = Event(), Event()

    def authorize(_):
        authenticate_agent(db, "review-reader", token)
        touched.set()
        assert released.wait(10)
        return True

    def fresh():
        try:
            now = authenticate_agent(db, "review-reader", token)
        except AgentAccessError:
            return False
        return (now.id, now.revision) == (before.id, before.revision)

    def read():
        if projection == "lineage":
            ref = LineageRef("fixture", "personal", "1")
            result = independent_origins(ref, lambda r: LineageNode(r, origin_group="root") if authorize(r) else None,
                                         fresh, max_nodes=1, max_depth=0, max_edges=0)
            return result.groups
        at = datetime(2026, 1, 5, tzinfo=timezone.utc)
        window = TimeInterval(at, open_end=True)
        row = ClaimVersionRef("fixture", "personal", 1, window, window)
        return project_claim_versions([row], valid_at=at, known_at=at,
                                      authorized_now=authorize, recheck_snapshot=fresh)

    with ThreadPoolExecutor(max_workers=1) as worker:
        future = worker.submit(read)
        try:
            assert touched.wait(10)
            revoke_grant(db, "review-reader")
        finally:
            released.set()
        assert future.result(timeout=10) is None


@pytest.mark.parametrize("point", ["before_commit", "after_commit"])
def test_real_process_exit_and_consumer_recovery(tmp_path, point):
    path = tmp_path / "recovery.db"
    db = Database(path)
    db.ensure_schema()
    db.close()
    program = """
import os, sys
from pathlib import Path
from cognitive_memory.storage.db import Database
from cognitive_memory.strategy.watermarks import ConsumerWatermarkStore
db = Database(Path(sys.argv[1]))
store = ConsumerWatermarkStore(db)
if sys.argv[2] == "before_commit":
    # Kill after the real effect INSERT, before watermark and commit.
    conn = db.connect()
    class CrashConnection:
        def execute(self, sql, values=()):
            result = conn.execute(sql, values)
            if "INSERT INTO consumer_effects" in " ".join(sql.split()):
                os._exit(70)
            return result
    from contextlib import contextmanager
    original = db.transaction
    @contextmanager
    def crashing_transaction():
        with original():
            yield CrashConnection()
    db.transaction = crashing_transaction
store.apply_effect_with_watermark(consumer="utility", event_id="recovery",
                                  effect_payload={"delta": 1}, next_position=1)
os._exit(71)
"""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DSH_MEMORY_", "MNEMOSYNE_"))}
    from cognitive_memory import __path__
    from pathlib import Path
    env["PYTHONPATH"] = str(Path(next(iter(__path__))).parent)
    process = subprocess.run([sys.executable, "-c", program, str(path), point], env=env,
                             timeout=20, capture_output=True)
    assert process.returncode == (70 if point == "before_commit" else 71), process.stderr
    reopened = Database(path)
    try:
        store = ConsumerWatermarkStore(reopened)
        expected = int(point == "after_commit")
        assert store.get_watermark("utility") == store.effect_count("utility") == expected
        result = store.apply_effect_with_watermark(consumer="utility", event_id="recovery",
                                                    effect_payload={"delta": 1}, next_position=1)
        assert bool(result["deduped"]) == bool(expected)
        assert store.get_watermark("utility") == store.effect_count("utility") == 1
    finally:
        reopened.close()


class FoldZone(tzinfo):
    def utcoffset(self, dt):
        return timedelta(hours=-5 if dt.fold else -4)

    def dst(self, dt):
        return timedelta(0)


def test_repeated_wall_time_has_distinct_absolute_history_boundaries():
    zone = FoldZone()
    start = datetime(2026, 11, 1, 1, 30, tzinfo=zone)
    end = start.replace(fold=1)
    assert TimeInterval(start, end).contains(start)
    assert TimeInterval(start, end).contains(datetime(2026, 11, 1, 6, tzinfo=timezone.utc))
    assert not TimeInterval(start, end).contains(end)
    assert TimeInterval(end, open_end=True).contains(start) is False
