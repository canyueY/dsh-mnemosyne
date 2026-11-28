from pathlib import Path
import runpy

import pytest


DRILL = runpy.run_path(str(Path(__file__).resolve().parents[3]/"docs"/"research"/"cca"/"rehearse_cca9.py"))


def test_cca9_real_backup_and_checked_restore_with_wal(tmp_path):
    receipt=DRILL["backup_rehearsal"](tmp_path)
    assert receipt["integrity"]=="ok" and receipt["foreign_key_errors"]==0
    assert all(receipt[k] for k in ("wal_data_recovered","later_source_write_preserved",
                                   "tampered_backup_refused","insufficient_disk_refused"))


def test_cca9_grey_routing_is_monotonic_and_halts_on_invariant_failure():
    receipt=DRILL["canary_rehearsal"]()
    assert [stage["observed_shadow"] for stage in receipt["stages"]]==[0,29,135]
    assert receipt["observed_after_stop"]==receipt["external_actions"]==0
    assert receipt["late_candidate_suppressed"] and receipt["stage_skip_denied"]


@pytest.mark.parametrize("conflict",[False,True])
def test_cca9_batch_compensation_preserves_later_writes(tmp_path,conflict):
    receipt=DRILL["batch_rehearsal"](tmp_path,conflict=conflict)
    assert receipt["later_write_preserved"]
    if conflict:
        assert receipt["conflict_denied"] and receipt["atomic_rollback_on_conflict"]
    else:
        assert receipt["restored"]==3 and receipt["rollback_replay_idempotent"]


def test_cca9_commit_unknown_is_reconciled_read_only(tmp_path):
    receipt=DRILL["reconcile_rehearsal"](tmp_path)
    assert receipt["observed_status"]=="commit_unknown" and receipt["reconciled_state"]=="revoked"
    assert receipt["retry_calls"]==0


def test_cca9_restore_never_targets_an_existing_bank(tmp_path):
    with pytest.raises(ValueError,match="fresh isolated destination"):
        DRILL["checked_restore"](tmp_path,{},tmp_path)
