"""Explicitly scoped, Rule-only work once foreground queues have been quiet."""
from dataclasses import dataclass, field
import os

from cognitive_memory.identity.grants import AgentAccessError
from cognitive_memory.retrieval.dream_store import run_dream


@dataclass(frozen=True)
class IdleDreamConfig:
    agent_id: str
    bank: str
    task_id: str
    token_env: str = field(repr=False)
    idle_seconds: float = 60
    interval_seconds: float = 300

    @classmethod
    def from_environment(cls):
        if os.environ.get("MNEMOSYNE_DREAM_IDLE") != "1":
            return None
        fields = [os.environ.get(f"MNEMOSYNE_DREAM_{suffix}", "").strip()
                  for suffix in ("AGENT_ID", "BANK", "TASK_CONTEXT_ID")]
        if not all(fields):
            raise ValueError("idle Dreaming requires an agent, Bank and task context")
        return cls(*fields, token_env="MNEMOSYNE_DREAM_AGENT_TOKEN")


class IdleDreamScheduler:
    def __init__(self, db, config, started):
        self.db, self.config = db, config
        self.last_busy = started
        self.next_run = started

    def tick(self, now, *, busy):
        if busy:
            self.last_busy = now
            return None
        if now < self.next_run or now - self.last_busy < self.config.idle_seconds:
            return None
        self.next_run = now + self.config.interval_seconds
        config = self.config
        try:
            return run_dream(
                self.db, agent_id=config.agent_id, bank=config.bank, task_id=config.task_id,
                token=os.environ.get(config.token_env, ""), if_changed=True,
            )
        except (AgentAccessError, PermissionError) as exc:
            return {"skipped": getattr(exc, "code", "grant_denied")}
