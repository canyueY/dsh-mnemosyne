# -*- coding: utf-8 -*-
"""CLI boundary. Credentials come from the environment, not from argv."""

from __future__ import annotations

import os
import sys

from cognitive_memory.bootstrap import build_context
from cognitive_memory.identity.grants import AgentAccessError, require_agent_access


def main() -> int:
    data = os.environ.get("CBCC_DATA_DIR", "")
    agent = os.environ.get("CBCC_AGENT_ID", "")
    token = os.environ.get("CBCC_AGENT_TOKEN", "")
    ctx = build_context(data_dir=data, token="cli-node")
    try:
        require_agent_access(ctx.db, agent, token, permission="memory.read", resource="cli.read")
    except AgentAccessError as exc:
        sys.stdout.write(exc.code + "\n")
        return 2
    finally:
        ctx.db.close()
    sys.stdout.write("allow\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
