# -*- coding: utf-8 -*-
from __future__ import annotations

import tempfile
import unittest

from cognitive_memory.bootstrap import build_context
from cognitive_memory.identity.grants import AgentAccessError, issue_grant, register_agent
from cognitive_memory.mcp.server import TOOLS, _dispatch


class McpObservePreviewTests(unittest.TestCase):
    def test_tools_include_observe_and_import_preview(self) -> None:
        names = {t["name"] for t in TOOLS}
        self.assertIn("memory_observe", names)
        self.assertIn("memory_import_preview", names)

    def test_observe_requires_confirm_and_works(self) -> None:
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        try:
            ctx = build_context(data_dir=tmp.name, token="t")
            try:
                register_agent(ctx.db, agent_id="agent:mcp", display_name="mcp")
                issued = issue_grant(
                    ctx.db,
                    "agent:mcp",
                    permissions=["memory.read", "memory.write"],
                    banks=["personal"],
                    expires_in_sec=3600,
                )
                auth = {"agent_id": "agent:mcp", "agent_token": issued["agent_token"]}
                with self.assertRaises(ValueError):
                    _dispatch(ctx.service, "memory_observe", {**auth, "content": "x"})
                out = _dispatch(
                    ctx.service,
                    "memory_observe",
                    {**auth, "content": "mcp observe", "confirm": True, "producer": "mcp-test"},
                )
                self.assertTrue(out.get("id"))
                preview = _dispatch(
                    ctx.service,
                    "memory_import_preview",
                    {
                        **auth,
                        "records": [
                            {
                                "source_system": "jsonl",
                                "source_record_id": "1",
                                "content": {"text": "preview"},
                            }
                        ],
                    },
                )
                self.assertEqual(preview.get("state"), "pending_approval")
                self.assertGreaterEqual(preview.get("count", 0), 1)
                missing = _dispatch(ctx.service, "claim.inspect", {**auth, "content": "synthetic-body-evd-1"})
                self.assertEqual(missing, {"available": False, "detail": "NOT AVAILABLE"})
                self.assertNotIn("synthetic-body-evd-1", str(missing))
                try:
                    _dispatch(ctx.service, "memory.search", {**auth, "query": "tea", "bank_id": "bank-b"})
                except AgentAccessError as exc:
                    published = {"message": exc.code}
                else:
                    self.fail("bank denial did not stop the tool")
                self.assertEqual(published["message"], "bank_denied")
                self.assertNotIn("synthetic-body-evd-1", str(published))
                self.assertNotIn("bank-b", str(published))
                proposed = _dispatch(
                    ctx.service,
                    "claim.propose",
                    {**auth, "content": "用户 喜欢 茶", "confirm": True, "bank_id": "personal"},
                )
                self.assertEqual(proposed["lifecycle"], "proposed")
                self.assertEqual(proposed["verification_status"], "unverified")
                self.assertFalse(proposed["verified"])
                with ctx.db.transaction() as conn:
                    conn.execute(
                        "UPDATE agent_grants SET expires_at=? WHERE agent_id=?",
                        ("2020-01-01T00:00:00Z", "agent:mcp"),
                    )
                from cognitive_memory.identity.grant_cache import invalidate_grant_cache

                invalidate_grant_cache("agent:mcp")
                with self.assertRaises(AgentAccessError) as caught:
                    _dispatch(ctx.service, "memory.search", {**auth, "query": "synthetic-body-evd-1"})
                self.assertEqual(caught.exception.code, "expired")
                self.assertNotIn("synthetic-body-evd-1", str(caught.exception))
            finally:
                ctx.db.close()
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
