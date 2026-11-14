# -*- coding: utf-8 -*-
"""Report whether this machine can prove two OS custody domains. It does not create accounts."""

from __future__ import annotations

import json
import sys


def main() -> int:
    # One developer session cannot mint a second OS account from this tool.
    report = {
        "mode_default": "personal",
        "enterprise_dual_account": "BLOCKED",
        "reason": "os_account_unproven",
        "personal_still_available": True,
    }
    json.dump(report, sys.stdout)
    sys.stdout.write("\n")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
