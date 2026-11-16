# -*- coding: utf-8 -*-
"""Recovery never picks the older of two unverified copies."""
from __future__ import annotations

import json

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_authority_protocol import AuthorityLog
from cognitive_memory.storage.trust_client_api import RECOVERY_REQUIRED


def reconcile_copies(primary: bytes, secondary: bytes, public) -> dict:
    try:
        left = AuthorityLog.verify_history(primary, public)
        right = AuthorityLog.verify_history(secondary, public)
    except (IsolatedMigrationError, json.JSONDecodeError, UnicodeError) as exc:
        return {"status": RECOVERY_REQUIRED, "reason": str(exc), "chosen": None}
    if left["head"]["state_digest"] == right["head"]["state_digest"]:
        return {"status": "matched", "reason": "copies_agree", "chosen": left["head"]["state_digest"], "latest_proven": False}
    return {"status": RECOVERY_REQUIRED, "reason": "local_copies_disagree", "chosen": None, "latest_proven": False}
