# -*- coding: utf-8 -*-
"""Child process used by the fault lab. It does not return a success status."""
from __future__ import annotations

import sys
from pathlib import Path

from cognitive_memory.storage.single_host import SingleHost


def main() -> None:
    root = Path(sys.argv[1])
    crash = sys.argv[2]
    host = SingleHost(root)
    if crash == "during_pin_advance":
        host.start(crash="during_pin_advance")
        return
    host.start()
    host.revoke_node("node-old", crash=crash)


if __name__ == "__main__":
    main()
