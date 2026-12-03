import tempfile
import unittest
from pathlib import Path

from cognitive_memory.release import commands


class ReleaseCommandTests(unittest.TestCase):
    def test_stage_and_rollback_stay_on_a_temporary_bank(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            wheel = root / "sample.whl"
            wheel.write_bytes(b"wheel")
            target = {"bank_root": str(root / "bank"), "wheel": str(wheel), "authorization_ref": "temp-auth"}
            staged = commands.stage(target)
            self.assertFalse(staged["live_bank"])
            db = Path(target["bank_root"]) / "data" / "memory.db"
            db.write_bytes(b"changed")
            restored = commands.rollback(target)
            self.assertEqual(Path(restored["restored"]).read_bytes()[:15], b"SQLite format 3")
            promoted = commands.promote(target)
            self.assertFalse(promoted["promoted_live"])

    def test_live_bank_is_refused(self) -> None:
        with self.assertRaises(SystemExit):
            commands.preflight({
                "bank_root": str(commands.LIVE_BANK),
                "wheel": __file__,
            })


if __name__ == "__main__":
    unittest.main()
