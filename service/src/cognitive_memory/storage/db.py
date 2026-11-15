# -*- coding: utf-8 -*-
"""SQLite 连接与事务辅助（单连接 + 锁，便于 Windows 下干净关闭）。"""

from __future__ import annotations

import sqlite3
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .migrations import apply_migrations, MIGRATIONS
from .startup_mode import StartupReadOnlyError


class _GuardedConnection(sqlite3.Connection):
    """Every explicit commit passes the active write profile."""

    def commit(self) -> None:
        from cognitive_memory.storage.write_profile import assert_business_write

        assert_business_write()
        super().commit()


class Database:
    def __init__(self, path: Path, *, startup_read_only: bool = False):
        self.path = Path(path)
        self.startup_read_only = bool(startup_read_only)
        if not self.startup_read_only:
            from cognitive_memory.storage.production_guard import refuse_live_production

            refuse_live_production(self.path)
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn: sqlite3.Connection | None = None
        self._initialized = False

    def connect(self) -> sqlite3.Connection:
        with self._lock:
            if self._conn is None:
                if self.startup_read_only:
                    if not self.path.is_file():
                        raise StartupReadOnlyError("database_missing")
                    self._conn = sqlite3.connect(
                        self.path.resolve().as_uri() + "?mode=ro",
                        uri=True,
                        check_same_thread=False,
                    )
                    self._conn.row_factory = sqlite3.Row
                    self._conn.execute("PRAGMA query_only=ON")
                    self._conn.execute("PRAGMA foreign_keys=ON")
                    self._conn.execute("PRAGMA temp_store=MEMORY")
                else:
                    self._conn = sqlite3.connect(
                        self.path,
                        check_same_thread=False,
                        factory=_GuardedConnection,
                    )
                    self._conn.row_factory = sqlite3.Row
                    self._conn.execute("PRAGMA journal_mode=WAL")
                    self._conn.execute("PRAGMA foreign_keys=ON")
                    self._conn.execute("PRAGMA temp_store=MEMORY")
                    self._conn.execute("PRAGMA busy_timeout=5000")
                    from cognitive_memory.storage.write_profile import profile_restricted

                    if profile_restricted():
                        # Hold the file lock after commit so another connection cannot write.
                        self._conn.execute("PRAGMA locking_mode=EXCLUSIVE")
                        self._conn.execute("BEGIN IMMEDIATE")
                        sqlite3.Connection.commit(self._conn)
            return self._conn

    def _check_schema_readonly(self, conn: sqlite3.Connection) -> None:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "schema_migrations" not in tables:
            raise StartupReadOnlyError("schema_migrations_missing")
        applied = {r[0] for r in conn.execute("SELECT id FROM schema_migrations")}
        pending = [mid for mid, _ in MIGRATIONS if mid not in applied]
        if pending:
            raise StartupReadOnlyError("schema_pending:" + pending[0])
        required = {
            "tms_beliefs": {"node_id", "status", "home_bank_id", "belief_instance_id"},
            "tms_justifications": {"id", "conclusion_id", "home_bank_id"},
            "agent_grants": {"id", "revision"},
        }
        for table, columns in required.items():
            if table not in tables:
                raise StartupReadOnlyError("table_missing:" + table)
            have = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
            missing = sorted(columns - have)
            if missing:
                raise StartupReadOnlyError(f"column_missing:{table}.{missing[0]}")
        pk = [row[1] for row in conn.execute("PRAGMA table_info(tms_beliefs)") if int(row[5] or 0) > 0]
        if pk != ["node_id"]:
            raise StartupReadOnlyError("tms_beliefs_pk")

    def ensure_schema(self) -> list[str]:
        with self._lock:
            if self._initialized:
                return []
            conn = self.connect()
            from cognitive_memory.storage.write_profile import profile_restricted

            if self.startup_read_only or profile_restricted():
                self._check_schema_readonly(conn)
                self._initialized = True
                return []
            from cognitive_memory.storage.production_guard import refuse_production_shaped

            refuse_production_shaped(conn)
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            applied = {r[0] for r in conn.execute("SELECT id FROM schema_migrations")} if "schema_migrations" in tables else set()
            pending = [mid for mid, _ in MIGRATIONS if mid not in applied]
            if pending and tables:
                if conn.in_transaction:
                    raise RuntimeError("schema_upgrade_requires_standalone_transaction")
                backups = self.path.parent / "migration-backups"
                backups.mkdir(exist_ok=True)
                dest = sqlite3.connect(backups / f"before-{pending[0]}-{uuid.uuid4().hex}.db")
                try:
                    conn.backup(dest)
                    if dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise RuntimeError("pre_migration_backup_invalid")
                finally:
                    dest.close()
            done = apply_migrations(conn)
            self._initialized = True
            return done

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    if self._conn.in_transaction:
                        self._conn.rollback()
                    self._conn.close()
                finally:
                    self._conn = None

    @contextmanager
    def exclusive(self) -> Iterator[sqlite3.Connection]:
        """持锁访问共享连接（dispatcher 等跨语句读写必须走这里）。"""
        with self._lock:
            yield self.connect()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        if self.startup_read_only:
            raise StartupReadOnlyError("write_forbidden")
        from cognitive_memory.storage.write_profile import assert_business_write

        assert_business_write()
        with self._lock:
            conn = self.connect()
            nested = conn.in_transaction
            savepoint = "sp_" + uuid.uuid4().hex
            conn.execute(f"SAVEPOINT {savepoint}" if nested else "BEGIN IMMEDIATE")
            try:
                yield conn
                if nested:
                    conn.execute(f"RELEASE SAVEPOINT {savepoint}")
                else:
                    conn.commit()
            except Exception:
                if nested:
                    conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
                    conn.execute(f"RELEASE SAVEPOINT {savepoint}")
                else:
                    conn.rollback()
                raise
