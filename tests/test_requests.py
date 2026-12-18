"""Exercise HTTP scope, sessions and failure handling."""

from threading import Event

import httpx
import pytest

from api_tester.data_types import Step
from api_tester.run_requests import RequestRunner, bind, pointer, safe_result
from api_tester.settings import Settings


def settings():
    return Settings("api.yaml", "http://localhost:8000", ["/items"], ["GET", "POST"],
                    {"owner": {"Authorization": "Bearer private"}}, [], [], 2, 2)


def test_scoped_request_binding_and_redaction():
    def handle(request):
        assert request.headers["Authorization"] == "Bearer private"
        assert request.url.path == "/items/42"
        return httpx.Response(200, json={"id": 42, "access_token": "private"})

    with RequestRunner(settings()) as runner:
        runner.clients["owner"] = httpx.Client(transport=httpx.MockTransport(handle))
        result = runner.send(Step("GET", "/items/{id}", "owner"), {"id": 42})
        assert result.status == 200
        assert safe_result(result)["response_body"]["access_token"] == "[REDACTED]"
        assert "Authorization" not in str(safe_result(result))
    assert bind({"count": "{{n}}"}, {"n": 3}) == {"count": 3}
    assert pointer({"data": [{"id": 42}]}, "/data/0/id") == 42


@pytest.mark.parametrize("path", ["https://example.com/items", "//example.com/items",
                                  "/items/../admin", "/items/%252e%252e/admin",
                                  "/other", "/items?secret=value"])
def test_scope_rejects_unsafe_paths(path):
    with RequestRunner(settings()) as runner:
        with pytest.raises(ValueError):
            runner.send(Step("GET", path))


def test_budget_cancel_and_timeout():
    cancel = Event()
    def timeout(request):
        raise httpx.ReadTimeout("timeout", request=request)
    with RequestRunner(settings(), cancel) as runner:
        runner.clients[""] = httpx.Client(transport=httpx.MockTransport(timeout))
        assert runner.send(Step("GET", "/items")).error == "timeout"
        assert runner.send(Step("GET", "/items")).error == "timeout"
        assert runner.send(Step("GET", "/items")).error == "request_budget_exhausted"
        cancel.set()
        assert runner.send(Step("GET", "/items")).error == "cancelled"


def test_redirect_is_not_followed():
    calls = []
    def redirect(request):
        calls.append(request.url)
        return httpx.Response(302, headers={"Location": "https://example.com/"})
    with RequestRunner(settings()) as runner:
        runner.clients[""] = httpx.Client(transport=httpx.MockTransport(redirect), follow_redirects=False)
        assert runner.send(Step("GET", "/items")).status == 302
    assert len(calls) == 1


def test_only_idempotency_headers_can_be_added():
    with RequestRunner(settings()) as runner:
        runner.clients[""] = httpx.Client(transport=httpx.MockTransport(
            lambda request: httpx.Response(201, json={"key": request.headers["Idempotency-Key"]})))
        assert runner.send(Step("POST", "/items", headers={"Idempotency-Key": "test"})).status == 201
        with pytest.raises(ValueError):
            runner.send(Step("POST", "/items", headers={"Authorization": "other"}))
