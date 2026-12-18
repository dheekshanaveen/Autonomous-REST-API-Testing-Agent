"""Shared data formats for plans and results."""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Step:
    method: str
    path: str
    identity: str = ""
    query: dict[str, Any] = field(default_factory=dict)
    body: Any = None
    capture: dict[str, str] = field(default_factory=dict)
    expect_status: list[int] = field(default_factory=list)
    response_schemas: dict[str, Any] = field(default_factory=dict)
    headers: dict[str, str] = field(default_factory=dict)


@dataclass
class Scenario:
    name: str
    rule: str
    steps: list[Step]
    check: str = "contract"
    options: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Scenario":
        return cls(**{**data, "steps": [Step(**step) for step in data["steps"]]})


@dataclass
class Operation:
    name: str
    method: str
    path: str
    parameters: list[dict[str, Any]]
    body_schema: dict[str, Any] | None
    responses: dict[str, Any]
    security: list[Any]
    links: dict[str, Any]


@dataclass
class RequestResult:
    method: str
    path: str
    identity: str
    query: dict[str, Any]
    request_body: Any
    status: int | None
    response_body: Any
    elapsed_ms: float
    error: str | None = None
    truncated: bool = False


@dataclass
class TestPlan:
    scenarios: list[Scenario]
    skipped: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TestPlan":
        return cls([Scenario.from_dict(item) for item in data["scenarios"]], data.get("skipped", []))


@dataclass
class Assessment:
    outcome: str
    category: str
    reason: str
    signature: str = ""


@dataclass
class VerifiedCase:
    scenario: Scenario
    assessment: Assessment
    runs: list[list[RequestResult]]
    reduced: Scenario | None = None
    reduction_note: str = "Not requested."
    reduction_attempts: int = 0
