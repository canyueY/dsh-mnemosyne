"""CLI for temporary-bank release commands. It does not touch the live bank."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cognitive_memory.release.commands import build, preflight, promote, rollback, stage

COMMANDS = {
    "preflight": preflight,
    "build": build,
    "stage": stage,
    "promote": promote,
    "rollback": rollback,
}


def main() -> None:
    if len(sys.argv) >= 2 and sys.argv[1] == "delivery":
        from cognitive_memory.release.delivery_cli import main as delivery_main
        raise SystemExit(delivery_main(sys.argv[2:]))
    if len(sys.argv) != 3 or sys.argv[1] not in COMMANDS:
        raise SystemExit("usage: reconstruction_release.py <preflight|build|stage|promote|rollback> target.json")
    target = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    print(json.dumps(COMMANDS[sys.argv[1]](target), ensure_ascii=False))


if __name__ == "__main__":
    main()
