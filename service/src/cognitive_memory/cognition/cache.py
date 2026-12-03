"""Cognition cache keys. A revoked or expired grant cannot reuse an entry."""

from __future__ import annotations

from typing import Any


class CognitionCache:
    def __init__(self) -> None:
        self._items: dict[tuple, Any] = {}

    def key(
        self,
        *,
        scene_id: str | None,
        scene_version: str | None,
        policy_version: str,
        model: str | None,
        bank_id: str,
        scope: str,
        permission_revision: str,
        dependency_version: str,
    ) -> tuple:
        return (
            scene_id,
            scene_version,
            policy_version,
            model,
            bank_id,
            scope,
            permission_revision,
            dependency_version,
        )

    def put(self, key: tuple, value: Any, *, permission_revision: str) -> None:
        self._items[key] = {"value": value, "permission_revision": permission_revision}

    def get(self, key: tuple, *, permission_revision: str) -> Any | None:
        row = self._items.get(key)
        if not row or row["permission_revision"] != permission_revision:
            return None
        return row["value"]

    def invalidate(self, *, permission_revision: str) -> int:
        doomed = [key for key, row in self._items.items() if row["permission_revision"] == permission_revision]
        for key in doomed:
            del self._items[key]
        return len(doomed)
