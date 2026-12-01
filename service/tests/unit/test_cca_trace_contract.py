import pytest
from pydantic import ValidationError

from cognitive_memory.tracing.cca_trace import CCATraceReceipt


def receipt(**kw):
    return CCATraceReceipt(request_id="request-1", policy_version="p1", stage="lineage", outcome="ok", **kw)


def test_trace_keeps_request_correlation_and_unknown_rate():
    assert receipt().success_rate is None
    assert receipt(successful=0, evaluated=0).success_rate is None
    assert receipt(successful=1, evaluated=2).success_rate == .5
    assert receipt().model_dump()["request_id"] == "request-1"


@pytest.mark.parametrize("payload", [{"raw_text": "private"}, {"successful": 1}, {"spent_units": 3, "budget_units": 2}])
def test_invalid_or_unreviewed_trace_payload_rejected(payload):
    with pytest.raises(ValidationError):
        receipt(**payload)
