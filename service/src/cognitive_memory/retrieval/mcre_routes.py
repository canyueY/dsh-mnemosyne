"""Opt-in transport for scoped U2 retrieval."""
import os
from pathlib import Path

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from cognitive_memory.identity.grants import AgentAccessError
from cognitive_memory.retrieval.mcre_u2 import retrieve
from cognitive_memory.retrieval.semantic import ProviderUnavailable


class McreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=4096)
    bank_id: str = Field(min_length=1, max_length=128)
    task_context_id: str = Field(min_length=1, max_length=128)
    token_budget: int = Field(default=4096, ge=1, le=4096, strict=True)


def register(app, service, prefix):
    @app.post(f"{prefix}/retrieve/mcre")
    def mcre(body: McreRequest, request: Request):
        model_dir = os.environ.get("MNEMOSYNE_MCRE_BGE_DIR")
        tokenizer = os.environ.get("MNEMOSYNE_MCRE_TOKENIZER")
        if not model_dir or not tokenizer or service.db.startup_read_only:
            raise HTTPException(503, detail={"code": "mcre_unavailable"})
        try:
            return retrieve(
                service.db, agent_id=request.headers.get("x-agent-id", ""),
                token=request.headers.get("x-agent-token", ""), bank=body.bank_id,
                task_id=body.task_context_id, query=body.query, token_budget=body.token_budget,
                model_dir=Path(model_dir).resolve(), tokenizer_path=Path(tokenizer).resolve(),
            )
        except AgentAccessError as exc:
            code = 409 if exc.code == "scope_changed" else 403
            raise HTTPException(code, detail={"code": exc.code}) from exc
        except ProviderUnavailable as exc:
            raise HTTPException(503, detail={"code": str(exc)}) from exc
