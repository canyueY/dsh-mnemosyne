# -*- coding: utf-8 -*-
"""Child process for an OS kill during SQLite Backup API restore.

The parent deletes this process with taskkill /F. Do not treat the exit code
as proof that the restored file is usable.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path


def _park(ready: Path, payload: dict) -> None:
    ready.write_text(json.dumps(payload), encoding="utf-8")
    time.sleep(60)


def main() -> int:
    stage, source, destination, ready_path = sys.argv[1:5]
    source_path = Path(source)
    dest = Path(destination)
    ready = Path(ready_path)
    if stage == "before_init":
        _park(ready, {"stage": stage, "opened": False, "backup_returned": False})
        return 0
    src = sqlite3.connect(source_path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        if stage == "after_connect":
            _park(ready, {"stage": stage, "opened": True, "backup_returned": False})
            return 0
        dest.parent.mkdir(parents=True, exist_ok=True)
        dst = sqlite3.connect(dest)
        try:
            parked = {"done": False}

            def progress(status: int, remaining: int, total: int) -> None:
                if stage == "during" and not parked["done"] and remaining > 0:
                    parked["done"] = True
                    _park(
                        ready,
                        {
                            "stage": stage,
                            "inside_api": True,
                            "pages_written": True,
                            "remaining": int(remaining),
                            "total": int(total),
                            "status": int(status),
                            "backup_returned": False,
                        },
                    )

            src.backup(dst, pages=1, progress=progress, sleep=0)
            if stage == "during":
                ready.write_text(
                    json.dumps({"stage": stage, "error": "backup_returned_before_kill"}),
                    encoding="utf-8",
                )
                return 2
            if stage == "after_backup":
                _park(ready, {"stage": stage, "opened": True, "backup_returned": True, "closed": False})
            dst.commit()
        finally:
            dst.close()
    finally:
        src.close()
    if stage == "after_close":
        _park(ready, {"stage": stage, "opened": False, "backup_returned": True, "closed": True})
    check = sqlite3.connect(dest.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        check.execute("PRAGMA integrity_check").fetchall()
    finally:
        check.close()
    if stage == "after_integrity":
        _park(ready, {"stage": stage, "integrity_ran": True, "cleaned": False})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
