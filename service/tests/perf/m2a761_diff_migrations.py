# -*- coding: utf-8 -*-
import sqlite3
from pathlib import Path
from cognitive_memory.storage.migrations import MIGRATIONS

path = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A761\copies\validation\data\memory.db")
conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
applied = [row[0] for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
conn.close()
prefix = [mid for mid, _sql in MIGRATIONS[: [mid for mid, _sql in MIGRATIONS].index("034_tms_home_bank_grant_revision") + 1]]
print("applied", len(applied))
print("prefix", len(prefix))
print("missing", sorted(set(prefix) - set(applied)))
print("extras", sorted(set(applied) - set(prefix)))
print("applied_tail", applied[-8:])
print("prefix_tail", prefix[-8:])
