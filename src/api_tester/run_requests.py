"""Execute scoped HTTP requests and collect evidence."""

from dataclasses import asdict
from threading import Event
from time import monotonic
from typing import Any
from urllib.parse import quote, unquote, urlsplit
import json
import re

import httpx

from api_tester.data_types import RequestResult, Scenario, Step
from api_tester.settings import Settings, identity_headers

SENSITIVE = re.compile(r"password|passwd|secret|token|authorization|api.?key|cookie|credential", re.I)
VARIABLE = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")
PATH_VARIABLE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
MAX_RESPONSE_BYTES = 1_000_000


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): "[REDACTED]" if SENSITIVE.search(str(key)) else redact(item)
                for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def safe_result(result: RequestResult) -> dict[str, Any]:
    return redact(asdict(result))


def pointer(value: Any, path: str) -> Any:
    if path == "":
        return value
    if not path.startswith("/"):
        raise ValueError("JSON pointers must be empty or start with /.")
    try:
        for part in path[1:].split("/"):
            key = part.replace("~1", "/").replace("~0", "~")
            value = value[int(key)] if isinstance(value, list) else value[key]
        return value
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ValueError(f"Missing response value at {path!r}.") from exc


def bind(value: Any, variables: dict[str, Any]) -> Any:
    if isinstance(value, dict):
        return {key: bind(item, variables) for key, item in value.items()}
    if isinstance(value, list):
        return [bind(item, variables) for item in value]
    if not isinstance(value, str):
        return value
    match = VARIABLE.fullmatch(value)
    if match:
        if match[1] not in variables:
            raise ValueError(f"Missing variable {match[1]!r}.")
        return variables[match[1]]
    def replace(match: re.Match[str]) -> str:
        if match[1] not in variables:
            raise ValueError(f"Missing variable {match[1]!r}.")
        return str(variables[match[1]])
    return VARIABLE.sub(replace, value)


class RequestRunner:
    """A bounded session per identity, with redirects disabled."""

    def __init__(self, settings: Settings, cancel: Event | None = None):
        self.settings = settings
        self.cancel = cancel or Event()
        self.count = 0
        self.clients: dict[str, httpx.Client] = {}

    def __enter__(self) -> "RequestRunner":
        return self

    def __exit__(self, *_: Any) -> None:
        self.clear_sessions()

    def clear_sessions(self) -> None:
        for client in self.clients.values():
            client.close()
        self.clients.clear()

    def _path(self, path: str) -> None:
        decoded = path
        for _ in range(3):
            decoded = unquote(decoded)
        parts = urlsplit(decoded)
        if (not decoded.startswith("/") or decoded.startswith("//") or "\\" in decoded
                or re.search(r"%[0-9A-Fa-f]{2}", decoded)
                or parts.scheme or parts.netloc or parts.query or parts.fragment
                or any(part in {".", ".."} for part in decoded.split("/"))):
            raise ValueError("Request path must be a safe relative API path.")
        if not any(prefix == "/" or decoded == prefix.rstrip("/") or
                   decoded.startswith(prefix.rstrip("/") + "/") for prefix in self.settings.allowed_paths):
            raise ValueError("Request path is outside the configured scope.")

    def send(self, step: Step, variables: dict[str, Any] | None = None) -> RequestResult:
        variables = variables or {}
        def path_value(match: re.Match[str]) -> str:
            if match[1] not in variables:
                raise ValueError(f"Missing path variable {match[1]!r}.")
            return quote(str(variables[match[1]]), safe="")
        path = PATH_VARIABLE.sub(path_value, step.path)
        self._path(path)
        if step.method.upper() not in self.settings.methods:
            raise ValueError(f"Method {step.method} is outside the configured scope.")
        query, body = bind(step.query, variables), bind(step.body, variables)
        headers = identity_headers(self.settings, step.identity)
        for name, value in step.headers.items():
            if name.lower() not in {"idempotency-key", "x-idempotency-key"} or not isinstance(value, str) or "\r" in value or "\n" in value:
                raise ValueError("Only valid idempotency headers are allowed in a step.")
            headers[name] = value
        result = RequestResult(step.method.upper(), path, step.identity, query, body, None, None, 0)
        if self.cancel.is_set():
            result.error = "cancelled"
            return result
        if self.count >= self.settings.max_requests:
            result.error = "request_budget_exhausted"
            return result
        self.count += 1
        client = self.clients.get(step.identity)
        if client is None:
            client = httpx.Client(timeout=self.settings.timeout, follow_redirects=False, trust_env=False)
            self.clients[step.identity] = client
        started = monotonic()
        try:
            with client.stream(result.method, self.settings.base_url + path, params=query, json=body, headers=headers) as response:
                result.status = response.status_code
                raw = bytearray()
                for chunk in response.iter_bytes():
                    remaining = MAX_RESPONSE_BYTES - len(raw)
                    raw.extend(chunk[:remaining])
                    if len(chunk) > remaining:
                        result.truncated = True
                        break
                if result.truncated:
                    result.response_body = "[Response exceeded the size limit]"
                else:
                    try:
                        result.response_body = json.loads(raw)
                    except (ValueError, UnicodeDecodeError):
                        result.response_body = raw.decode("utf-8", errors="replace")
        except httpx.TimeoutException:
            result.error = "timeout"
        except httpx.RequestError as exc:
            result.error = type(exc).__name__
        finally:
            result.elapsed_ms = round((monotonic() - started) * 1000, 2)
        return result


def run_scenario(runner: RequestRunner, scenario: Scenario) -> list[RequestResult]:
    variables: dict[str, Any] = {}
    results = []
    for step in scenario.steps:
        try:
            result = runner.send(step, variables)
        except ValueError as exc:
            results.append(RequestResult(step.method, step.path, step.identity, {}, None,
                                         None, None, 0, error=str(exc)))
            break
        results.append(result)
        if result.error or result.truncated:
            break
        if step.expect_status and result.status not in step.expect_status:
            result.error = "Prerequisite response status did not match."
            break
        if step.capture:
            try:
                for name, location in step.capture.items():
                    variables[name] = pointer(result.response_body, location)
            except ValueError as exc:
                result.error = str(exc)
                break
    return results
