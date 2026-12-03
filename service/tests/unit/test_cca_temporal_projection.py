from datetime import datetime, timezone

import pytest

from cognitive_memory.claims.temporal_projection import ClaimVersionRef, TimeInterval, project_claim_versions


def day(d):
    return datetime(2026, 1, d, tzinfo=timezone.utc)


def test_late_correction_keeps_what_was_known_before_boundary():
    old = ClaimVersionRef("same", "personal", 1, TimeInterval(day(1), open_end=True), TimeInterval(day(2), day(10)))
    corrected = ClaimVersionRef("same", "personal", 2, TimeInterval(day(1), open_end=True), TimeInterval(day(10), open_end=True))
    for known, revision in [(9, 1), (10, 2)]:
        result = project_claim_versions([old, corrected], valid_at=day(3), known_at=day(known),
                                        authorized_now=lambda _: True, recheck_snapshot=lambda: True)
        assert [(r.claim.revision, r.status) for r in result] == [(revision, "valid")]


def test_unknown_boundary_and_current_authorization():
    unknown = ClaimVersionRef("a", "personal", 1, TimeInterval(day(1), open_end=True), TimeInterval(day(1)))
    private = ClaimVersionRef("b", "private", 1, unknown.validity, unknown.transaction)
    kwargs = dict(valid_at=day(3), known_at=day(9), authorized_now=lambda r: r.bank_id == "personal")
    rows = project_claim_versions([unknown, private], **kwargs, recheck_snapshot=lambda: True)
    assert [(x.claim.claim_id, x.status) for x in rows] == [("a", "unknown")]
    assert project_claim_versions([unknown], **kwargs, recheck_snapshot=lambda: False) is None


def test_transaction_and_validity_are_bounded_independently():
    row = ClaimVersionRef("a", "personal", 1, TimeInterval(day(1), day(4)), TimeInterval(day(2), open_end=True))
    assert project_claim_versions([row], valid_at=day(4), known_at=day(7),
                                  authorized_now=lambda _: True, recheck_snapshot=lambda: True)[0].status == "invalid_at"
    with pytest.raises(ValueError, match="timezone"):
        project_claim_versions([row], valid_at=datetime(2026, 1, 4), known_at=day(7),
                               authorized_now=lambda _: True, recheck_snapshot=lambda: True)
