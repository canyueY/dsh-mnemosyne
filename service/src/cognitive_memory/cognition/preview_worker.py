"""Standalone bounded computation. The parent's lease owns the response."""
import json
import sys
from contextlib import closing
from pathlib import Path

from cognitive_memory.cognition.learning_preview import preview_learning
from cognitive_memory.storage.db import Database


def main():
    with closing(Database(Path(sys.argv[1]), startup_read_only=True)) as db:
        args = json.load(sys.stdin)
        draft = preview_learning(db, args["bank"], after=args["cursor"], limit=args["limit"])
    counter = draft["counter_evidence"]
    print(json.dumps({"evaluated": draft["evaluated_claims"], "covered": counter["covered"],
                      "counter_total": counter["evaluated"]}))


if __name__ == "__main__":
    main()
