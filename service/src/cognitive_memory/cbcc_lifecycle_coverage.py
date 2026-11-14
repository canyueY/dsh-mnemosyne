# -*- coding: utf-8 -*-
"""Owner lifecycle coverage. BLOCKED means the path is not governed yet."""

from __future__ import annotations

ENTRY_COVERAGE = {
    "http": "GATED",
    "in_process_agent": "GATED",
    "mcp_stdio": "GATED",
    "cli_guarded_call": "GATED",
    "node_admin_metadata": "GATED",
    "dispatcher": "BLOCKED",
    "dispatcher_federation": "GATED",
    "background_tasks": "BLOCKED",
    "cbcc_tasks": "GATED",
    "raw_sql": "BLOCKED",
}
