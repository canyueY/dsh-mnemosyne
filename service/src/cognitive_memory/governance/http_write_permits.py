"""Transport for scoped write permits. Secrets are headers and never response audit fields."""
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
import sqlite3

from cognitive_memory.governance import governed_operations as operations, write_permits as ledger


class IssueIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: str = Field(min_length=1,max_length=64)
    target_id: str = Field(min_length=1,max_length=200)
    payload: dict = Field(default_factory=dict)
    ttl_seconds: int = Field(default=300,ge=1,le=600,strict=True)


def _credentials(request, access=None):
    values = [request.headers.get(f"x-permit-{name}", "") for name in ("agent-id","grant-id","agent-token")]
    if not all(values) or any(len(v)>256 for v in values):
        raise HTTPException(403,detail={"code":"permit_grant_required"})
    credentials=ledger.GrantCredentials(*values)
    if access is not None and not access.is_node_admin and (
        access.actor_id,access.grant_id
    ) != (credentials.agent_id,credentials.grant_id):
        raise HTTPException(403,detail={"code":"permit_grant_mismatch"})
    return credentials


def _token(request, permit_id=None):
    ref=request.headers.get("x-write-permit-id","")
    token=request.headers.get("x-write-permit-token","")
    if not ref or not token or max(len(ref),len(token))>256:
        raise HTTPException(428,detail={"code":"write_permit_required"})
    if permit_id is not None and ref!=permit_id:
        raise HTTPException(403,detail={"code":"permit_denied"})
    return ledger.PermitCredentials(ref,token)


def _reject(exc):
    reason=str(exc)
    if reason in {"grant_denied", "permit_denied", "target_scope_unbound",
                  "self_authority_change_denied", "grant_permission_expansion",
                  "cross_bank_derivation_denied"}:
        code=403
    elif reason=="target_unavailable":
        code=404
    elif reason=="unsupported_operation":
        code=422
    else:
        code=409
    raise HTTPException(code,detail={"code":reason}) from exc


def issue(service, request, body):
    access=_credentials(request)
    try:
        return operations.issue(service,access=access,operation=body.operation,target=body.target_id,
                                payload=body.payload,ttl_seconds=body.ttl_seconds)
    except ledger.PermitError as exc:
        _reject(exc)
    except (ValidationError,TypeError,ValueError) as exc:
        raise HTTPException(422,detail={"code":"invalid_permit_intent"}) from exc


def read(service,request,permit_id):
    token=_token(request,permit_id)
    access=_credentials(request)
    try:
        return ledger.lookup(service,access=access,permit=token)
    except ledger.PermitError as exc:
        _reject(exc)


def apply(service,request,operation,target,payload,mutate,*, access=None):
    token=_token(request)
    credentials=_credentials(request,access)
    try:
        return operations.execute(service,access=credentials,permit=token,operation=operation,target=target,
                                  payload=payload,mutate=lambda:mutate(credentials.agent_id))
    except ledger.PermitError as exc:
        _reject(exc)
    except (ValidationError, TypeError) as exc:
        raise HTTPException(422,detail={"code":"invalid_permit_intent"}) from exc
    except sqlite3.Error as exc:
        raise HTTPException(503,detail={"code":"commit_unknown","permit_id":token.permit_id,
                                        "verify":"read_write_permit_receipt"}) from exc
