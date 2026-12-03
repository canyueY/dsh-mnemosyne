"""Exact conditions for isolated individual models; no implicit global context."""
from dataclasses import dataclass
from datetime import datetime, timezone


def absolute_time(value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise ValueError("absolute timestamp required")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class ProfileScope:
    subject: str
    bank: str
    context: tuple[tuple[str, str], ...]

    def __post_init__(self):
        if not self.subject.strip() or not self.bank.strip():
            raise ValueError("explicit subject and Bank required")
        keys = set()
        for key, value in self.context:
            if not key.strip() or not value.strip() or key in keys:
                raise ValueError("context keys must be unique and explicit")
            keys.add(key)
        if not keys:
            raise ValueError("explicit context required")
        object.__setattr__(self, "context", tuple(sorted(self.context)))
