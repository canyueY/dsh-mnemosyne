"""Run the explicitly promoted candidate while holding the release writer lease."""
from contextlib import closing
from pathlib import Path
import sys

from cognitive_memory.release import delivery
from cognitive_memory.storage.migrations import MIGRATIONS


def run(pointer_path, expected_mode, token):
    pointer = Path(pointer_path).resolve(strict=True)
    mirror = expected_mode == "mirror"
    owner = pointer.parent.parent if mirror else pointer.parent
    with delivery._control(owner):
        active = delivery._read(pointer)
        if active["mode"] != expected_mode or expected_mode not in {"mirror", "canary", "writable"}:
            raise delivery.Gate(60, "managed_pointer_changed")
        stage = Path(active["bank_root"]).parent
        receipt = delivery._read(stage / "stage.json")
        action = "cutover" if expected_mode == "writable" else expected_mode
        command = delivery._read(stage / (action + ".json"))
        if (stage.parent != owner or active["bank_root"] != str(stage / "candidate")
                or Path(active["python"]).resolve() != Path(sys.executable).resolve()
                or receipt["manifest_sha256"] != active["release"]
                or command["phase"] != "committed"):
            raise delivery.Gate(60, "managed_pointer_not_authorized")
        if mirror:
            control = Path(active["control_pointer"])
            if (command["mirror_pointer"] != str(pointer) or control.parent != owner
                    or delivery._read(control) != receipt["pointer_before"]
                    or (stage / "canary.json").exists()):
                raise delivery.Gate(60, "mirror_tier_closed")
        elif command["after"] != active or command["binding"]["pointer"] != str(pointer):
            raise delivery.Gate(60, "managed_pointer_not_authorized")
        candidate = stage / "candidate"
        if delivery.node_running(candidate):
            raise delivery.Gate(40, "writer_not_stopped")
        with closing(delivery._ro(delivery._db(candidate))) as connection:
            ids = [row[0] for row in connection.execute("SELECT id FROM schema_migrations ORDER BY id")]
        if ids != sorted(key for key, _ in MIGRATIONS):
            raise delivery.Gate(10, "managed_pointer_schema_mismatch")
        from cognitive_memory.main import main

        args = ["--host", "127.0.0.1", "--port", "0", "--data-dir", str(candidate),
                "--token", token, "--no-dispatcher"]
        if mirror:
            args.append("--startup-read-only")
        return main(args, managed_release=active)


if __name__ == "__main__":
    raise SystemExit(run(*sys.argv[1:]))
