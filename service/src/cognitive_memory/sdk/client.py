# -*- coding: utf-8 -*-
from __future__ import annotations

from typing import Any, Protocol


class MnemosyneClientError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None, body: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class _Session(Protocol):
    def request(self, method: str, url: str, **kwargs: Any) -> Any: ...

    def close(self) -> None: ...  # optional


class MnemosyneClient:
    """REST 薄封装：认证 → 观察 → 检索 → 反馈 → 失效。不依赖 DSH。

    ``session`` 可注入 FastAPI ``TestClient`` 或 ``httpx.Client``。
    """

    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        timeout: float = 30.0,
        api_prefix: str = "/api/v1",
        session: Any | None = None,
    ):
        self.base_url = (base_url or "").rstrip("/")
        self.token = token
        self.api_prefix = api_prefix.rstrip("/") or "/api/v1"
        self._owns_session = session is None
        if session is not None:
            self._client = session
        else:
            import httpx

            self._client = httpx.Client(
                base_url=self.base_url or "http://127.0.0.1",
                timeout=timeout,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )

    def close(self) -> None:
        if self._owns_session:
            close = getattr(self._client, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    pass

    def __enter__(self) -> "MnemosyneClient":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    @staticmethod
    def _permit_headers(grant: dict[str, str]) -> dict[str, str]:
        names = {"agent_id":"X-Permit-Agent-Id", "grant_id":"X-Permit-Grant-Id",
                 "agent_token":"X-Permit-Agent-Token", "permit_id":"X-Write-Permit-Id",
                 "permit_token":"X-Write-Permit-Token"}
        return {header:grant[key] for key,header in names.items() if key in grant}

    def issue_write_permit(self, grant: dict[str, str], operation: str, target_id: str,
                           payload: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._request("POST", "/write-permits", headers=self._permit_headers(grant),
                             json={"operation":operation,"target_id":target_id,"payload":payload or {}})

    def read_write_permit(self, permit: dict[str, str]) -> dict[str, Any]:
        from urllib.parse import quote
        ref=quote(permit["permit_id"],safe="")
        return self._request("GET", f"/write-permits/{ref}/receipt", headers=self._permit_headers(permit))

    def write_agent_grant(self, agent_id: str, payload: dict[str, Any], *, permit: dict[str, str]) -> dict[str, Any]:
        from urllib.parse import quote
        return self._request("POST", f"/agents/{quote(agent_id, safe='')}/grants",
                             json=payload, headers=self._permit_headers(permit))

    def revoke_agent_grant(self, agent_id: str, *, reason: str = "", permit: dict[str, str]) -> dict[str, Any]:
        from urllib.parse import quote
        return self._request("POST", f"/agents/{quote(agent_id, safe='')}/revoke",
                             json={"reason": reason}, headers=self._permit_headers(permit))

    def _url(self, path: str) -> str:
        # TestClient 通常要绝对 path；httpx Client 用相对 path
        return f"{self.api_prefix}{path}"

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        headers = dict(kwargs.pop("headers", {}) or {})
        headers.setdefault("Authorization", f"Bearer {self.token}")
        headers.setdefault("Content-Type", "application/json")
        url = self._url(path)
        resp = self._client.request(method, url, headers=headers, **kwargs)
        status = getattr(resp, "status_code", 0)
        if status >= 400:
            try:
                body = resp.json()
            except Exception:
                body = getattr(resp, "text", None)
            raise MnemosyneClientError(
                f"{method} {path} -> {status}",
                status_code=status,
                body=body,
            )
        if status == 204:
            return {}
        content = getattr(resp, "content", None)
        if content is not None and not content:
            return {}
        return resp.json()

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    def capture_sensenow(self, body: dict, *, agent_id: str, agent_token: str,
                         request_id: str | None = None) -> dict[str, Any]:
        """Import only under an explicit agent grant, with a Core receipt."""
        if not agent_id or not agent_token:
            raise ValueError("agent_credentials_required")
        headers = {"X-Agent-Id": agent_id, "X-Agent-Token": agent_token}
        if request_id:
            headers["X-Request-Id"] = request_id
        return self._request("POST", "/cognition/sensenow/captures", json=body, headers=headers)

    def health_probes(
        self,
        *,
        include_write_probe: bool = False,
        write_probe_namespace: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"include_write_probe": include_write_probe}
        if write_probe_namespace:
            params["write_probe_namespace"] = write_probe_namespace
        return self._request("GET", "/cognition/health/probes", params=params)

    def health_explain(self, *, subject: str = "health", ref_id: str | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {"subject": subject}
        if ref_id:
            params["ref_id"] = ref_id
        return self._request("GET", "/cognition/health/explain", params=params)

    def observe(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/observations", json=payload)

    def propose(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/memories", json=payload)

    def retrieve(self, query: str, **extra: Any) -> dict[str, Any]:
        body = {"query": query, **extra}
        return normalize_retrieval(self._request("POST", "/retrieve", json=body))

    def retrieve_mcre(self, query: str, *, bank_id: str, task_context_id: str,
                      agent_id: str, agent_token: str, token_budget: int = 4096) -> dict[str, Any]:
        return self._request(
            "POST", "/retrieve/mcre",
            json={"query": query, "bank_id": bank_id, "task_context_id": task_context_id,
                  "token_budget": token_budget},
            headers={"X-Agent-Id": agent_id, "X-Agent-Token": agent_token},
        )

    def search(self, query: str, **extra: Any) -> dict[str, Any]:
        body = {"query": query, **extra}
        return self._request("POST", "/memories/search", json=body)

    def feedback(
        self,
        memory_id: str,
        *,
        useful: bool | None = None,
        incorrect: bool | None = None,
        note: str = "",
        feedback_kind: str = "unclassified",
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/feedback",
            json={
                "memory_id": memory_id,
                "useful": useful,
                "incorrect": incorrect,
                "note": note,
                "producer": "mnemosyne-sdk",
                "feedback_kind": feedback_kind,
            },
        )

    def forget(self, memory_id: str, *, hard: bool = False) -> dict[str, Any]:
        return self._request(
            "DELETE",
            f"/memories/{memory_id}",
            params={"hard": hard},
        )

    def contract(self) -> dict[str, Any]:
        return self._request("GET", "/contract")

    def select_answer(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/answers/select", json=payload)

    def record_session_message(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/sessions/messages", json=payload)

    def record_session_delivery(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/sessions/deliveries", json=payload)

    def save_session_checkpoint(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/sessions/checkpoints", json=payload)

    def get_session_checkpoint(self, checkpoint_id: str) -> dict[str, Any]:
        return self._request("GET", f"/cognition/sessions/checkpoints/{checkpoint_id}")

    def resume_session_checkpoint(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/sessions/checkpoints/resume", json=payload)

    def record_usage_receipt(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/usage/receipts", json=payload)

    def usage_report(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/usage/report", json=payload)

    def plan_execution(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/executions/plan", json=payload)

    def execution_save(self, proposal_id: str) -> dict[str, Any]:
        return self._request("POST", f"/cognition/executions/{proposal_id}/save")

    def execution_adopt(self, proposal_id: str, *, permit: dict[str, str] | None = None) -> dict[str, Any]:
        return self._request("POST", f"/cognition/executions/{proposal_id}/adopt",
                             headers=self._permit_headers(permit or {}))

    def execution_confirm(self, proposal_id: str) -> dict[str, Any]:
        return self._request("POST", f"/cognition/executions/{proposal_id}/confirm")

    def execution_observe(self, proposal_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/cognition/executions/{proposal_id}/observe", json=payload)

    def run_cognitive_task(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/tasks/run", json=payload)

    def register_validation_suite(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/validation-suites", json=payload)

    def record_cognitive_result(self, run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/cognition/tasks/{run_id}/feedback", json=payload)

    def propose_learning_update(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/learning-updates", json=payload)

    def evaluate_learning_update(self, update_id: str) -> dict[str, Any]:
        return self._request("POST", f"/cognition/learning-updates/{update_id}/evaluate")

    def apply_learning_update(self, update_id: str, *, confirm: bool = False,
                                permit: dict[str, str] | None = None) -> dict[str, Any]:
        return self._request("POST", f"/cognition/learning-updates/{update_id}/apply", params={"confirm": confirm},
                             headers=self._permit_headers(permit or {}))

    def rollback_learning_update(self, update_id: str, *, confirm: bool = False,
                                permit: dict[str, str] | None = None) -> dict[str, Any]:
        return self._request("POST", f"/cognition/learning-updates/{update_id}/rollback", params={"confirm": confirm},
                             headers=self._permit_headers(permit or {}))

    def record_profile_hypothesis(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/profile-hypotheses", json=payload)

    def register_prediction(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/predictions", json=payload)

    def record_prediction_outcome(self, prediction_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/cognition/predictions/{prediction_id}/outcomes", json=payload)

    def create_perception(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/perceptions", json=payload)

    def get_perception(self, run_id: str) -> dict[str, Any]:
        return self._request("GET", f"/cognition/perceptions/{run_id}")

    def patch_perception(self, run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/cognition/perceptions/{run_id}/patches", json=payload)

    def create_demonstration(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/demonstrations", json=payload)

    def reproduce_demonstration(self, demonstration_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/cognition/demonstrations/{demonstration_id}/reproduce", json=payload)

    def register_prediction(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/predictions", json=payload)

    def record_prediction_outcome(self, prediction_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/cognition/predictions/{prediction_id}/outcomes", json=payload)

    def create_perception(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/perceptions", json=payload)

    def get_perception(self, run_id: str) -> dict[str, Any]:
        return self._request("GET", f"/cognition/perceptions/{run_id}")

    def patch_perception(self, run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/cognition/perceptions/{run_id}/patches", json=payload)

    def create_demonstration(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cognition/demonstrations", json=payload)

    def reproduce_demonstration(self, demonstration_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/cognition/demonstrations/{demonstration_id}/reproduce", json=payload)


def normalize_retrieval(result: dict[str, Any] | None) -> dict[str, Any]:
    """Keep count and token_estimate numeric and brief a string."""
    raw = dict(result or {})
    blocked = str(raw.get("status") or "") == "CONTEXT_UNAVAILABLE"
    brief = raw.get("brief")
    count = raw.get("count")
    tokens = raw.get("token_estimate")
    raw["brief"] = "" if blocked or brief is None else str(brief)
    raw["count"] = 0 if blocked or count is None else int(count)
    raw["token_estimate"] = 0 if blocked or tokens is None else int(tokens)
    if blocked or not isinstance(raw.get("items"), list):
        raw["items"] = [] if blocked else list(raw.get("items") or [])
    if blocked or not isinstance(raw.get("fragments"), list):
        raw["fragments"] = [] if blocked else list(raw.get("fragments") or [])
    if blocked:
        raw["items"] = []
        raw["fragments"] = []
        raw["retrieval_ready"] = False
        raw["context_status"] = raw.get("context_status") or "unavailable"
        raw["detail"] = raw.get("detail") or "budget_insufficient"
        raw["context_usable"] = False
    else:
        raw["context_usable"] = bool(raw.get("brief"))
    return raw
