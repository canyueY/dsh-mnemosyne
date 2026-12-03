"""Read-only dual-time projection over explicitly bounded Claim versions."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Iterable, Literal, Mapping


@dataclass(frozen=True)
class TimeInterval:
    """Half-open interval. Explicit open_end distinguishes infinity from unknown."""

    start: datetime | None
    end: datetime | None = None
    open_end: bool = False

    def contains(self, instant: datetime) -> bool | None:
        if any(t is not None and t.utcoffset() is None for t in (self.start, self.end, instant)):
            raise ValueError("timezone required")
        start = self.start.astimezone(timezone.utc) if self.start is not None else None
        end = self.end.astimezone(timezone.utc) if self.end is not None else None
        instant = instant.astimezone(timezone.utc)
        if end is not None and (self.open_end or start is not None and end <= start):
            raise ValueError("invalid time interval")
        if start is not None and instant < start:
            return False
        if end is not None and instant >= end:
            return False
        if self.start is None or (self.end is None and not self.open_end):
            return None
        return True


@dataclass(frozen=True)
class ClaimVersionRef:
    claim_id: str
    bank_id: str
    revision: int
    validity: TimeInterval
    transaction: TimeInterval
    superseded: bool = False

    @classmethod
    def from_claim_snapshot(
        cls, claim: Mapping, *, transaction: TimeInterval, validity_open_end: bool = False,
        superseded: bool = False,
    ) -> ClaimVersionRef:
        """A missing transaction boundary remains unknown; never infer it from updated_at."""
        start, end = (claim.get(key) for key in ("validity_from", "validity_to"))
        return cls(
            claim_id=claim["id"], bank_id=claim["bank_id"], revision=claim["version"],
            validity=TimeInterval(
                datetime.fromisoformat(start.replace("Z", "+00:00")) if start else None,
                datetime.fromisoformat(end.replace("Z", "+00:00")) if end else None,
                open_end=validity_open_end,
            ),
            transaction=transaction,
            superseded=superseded,
        )


@dataclass(frozen=True)
class TemporalMatch:
    claim: ClaimVersionRef
    status: Literal["valid", "superseded", "unknown", "invalid_at"]


def project_claim_versions(
    versions: Iterable[ClaimVersionRef],
    *,
    valid_at: datetime,
    known_at: datetime,
    authorized_now: Callable[[ClaimVersionRef], bool],
    recheck_snapshot: Callable[[], bool],
) -> tuple[TemporalMatch, ...] | None:
    """None means authorization or revision changed before disclosure."""
    if valid_at.utcoffset() is None or known_at.utcoffset() is None:
        raise ValueError("queries require timezone-aware timestamps")
    output = []
    for row in versions:
        if not authorized_now(row):
            continue
        known = row.transaction.contains(known_at)
        if known is False:
            continue
        valid = row.validity.contains(valid_at)
        if known is None or valid is None:
            status = "unknown"
        elif row.superseded:
            status = "superseded"
        else:
            status = "valid" if valid else "invalid_at"
        output.append(TemporalMatch(row, status))
    return tuple(output) if recheck_snapshot() else None
