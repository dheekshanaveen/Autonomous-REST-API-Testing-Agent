"""Build bounded, reproducible tests from API descriptions."""

from copy import deepcopy
from typing import Any
import re

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError

from api_tester.data_types import Scenario, Step, TestPlan
from api_tester.read_api import ApiDescription
from api_tester.settings import Settings


def valid(value: Any, schema: dict[str, Any]) -> bool:
    try:
        return Draft202012Validator(schema, format_checker=FormatChecker()).is_valid(value)
    except (SchemaError, TypeError, ValueError):
        return False


def example(schema: dict[str, Any], depth: int = 0) -> Any:
    """Make one small value and verify it against the schema."""
    if depth > 12 or not isinstance(schema, dict):
        raise ValueError("Unsupported or deeply nested schema.")
    candidates = []
    for key in ("example", "default", "const"):
        if key in schema:
            candidates.append(schema[key])
    candidates.extend(schema.get("examples", [])[:3])
    candidates.extend(schema.get("enum", [])[:3])
    for key in ("oneOf", "anyOf"):
        for branch in schema.get(key, [])[:5]:
            try:
                candidates.append(example(branch, depth + 1))
            except ValueError:
                pass
    kind = schema.get("type")
    kinds = kind if isinstance(kind, list) else [kind]
    if "object" in kinds or "properties" in schema:
        props = schema.get("properties", {})
        required = schema.get("required", [])
        if len(required) > 50:
            raise ValueError("Too many required fields.")
        candidates.append({key: example(props.get(key, {}), depth + 1) for key in required})
    if "array" in kinds:
        size = schema.get("minItems", 0)
        if size <= 5:
            candidates.append([example(schema.get("items", {}), depth + 1) for _ in range(size)])
    if "string" in kinds:
        formats = {"email": "test@example.com", "uuid": "00000000-0000-4000-8000-000000000001",
                   "date": "2025-01-01", "date-time": "2025-01-01T00:00:00Z", "uri": "https://example.com"}
        candidates.append(formats.get(schema.get("format"), "x" * min(256, max(1, schema.get("minLength", 1)))))
    if "integer" in kinds or "number" in kinds:
        minimum = schema.get("minimum", 1)
        if "exclusiveMinimum" in schema:
            minimum = max(minimum, schema["exclusiveMinimum"] + 1)
        candidates.extend([int(minimum) if "integer" in kinds else minimum, 0, 1])
    if "boolean" in kinds:
        candidates.append(True)
    if "null" in kinds or kind is None:
        candidates.append(None)
    for value in candidates:
        if valid(value, schema):
            return deepcopy(value)
    raise ValueError("Could not construct a valid example for this schema.")


def invalid_bodies(body: Any, schema: dict[str, Any]) -> list[tuple[str, Any]]:
    """Mutate one field at a time and retain only schema-invalid values."""
    candidates: list[tuple[str, Any]] = []
    if isinstance(body, dict):
        for key in schema.get("required", []):
            if key in body:
                changed = deepcopy(body)
                del changed[key]
                candidates.append((f"missing {key}", changed))
        for key, value in list(body.items())[:20]:
            prop = schema.get("properties", {}).get(key, {})
            changed = deepcopy(body)
            changed[key] = "wrong" if not isinstance(value, str) else 123
            candidates.append((f"wrong type {key}", changed))
            if "minimum" in prop and isinstance(prop["minimum"], (int, float)):
                changed = deepcopy(body)
                changed[key] = prop["minimum"] - 1
                candidates.append((f"below minimum {key}", changed))
            if "minLength" in prop and prop["minLength"] > 0:
                changed = deepcopy(body)
                changed[key] = ""
                candidates.append((f"too short {key}", changed))
        if schema.get("additionalProperties") is False:
            candidates.append(("extra field", {**body, "unexpected_test_field": True}))
    else:
        candidates.append(("wrong type", {} if body is None else None))
    return [(name, value) for name, value in candidates[:30] if not valid(value, schema)]


def build_plan(description: ApiDescription, settings: Settings) -> TestPlan:
    scenarios: list[Scenario] = []
    skipped = list(description.warnings)
    first_identity = next(iter(settings.identities), "")
    for operation in description.operations:
        label = operation.name
        if operation.method not in settings.methods:
            skipped.append(f"{label}: method outside configured scope.")
            continue
        if re.search(r"\{[^}]+\}", operation.path):
            skipped.append(f"{label}: needs a path value or a stateful scenario.")
            continue
        identity = first_identity if operation.security and all(bool(s) for s in operation.security) else ""
        if operation.security and all(bool(s) for s in operation.security) and not identity:
            skipped.append(f"{label}: authentication required and no identity configured.")
            continue
        query = {}
        unsupported = False
        try:
            for parameter in operation.parameters:
                if not parameter.get("required"):
                    continue
                if parameter.get("in") != "query":
                    unsupported = True
                    break
                query[parameter["name"]] = example(parameter.get("schema", {}))
            body = example(operation.body_schema) if operation.body_schema is not None else None
        except (ValueError, TypeError, KeyError) as exc:
            skipped.append(f"{label}: {exc}")
            continue
        if unsupported:
            skipped.append(f"{label}: required non-query parameter needs configuration.")
            continue
        step = Step(operation.method, operation.path, identity, query, body,
                    response_schemas=operation.responses)
        scenarios.append(Scenario(f"{label} contract", "Response follows the API description.", [step]))
        if identity and operation.method == "GET":
            anonymous = deepcopy(step)
            anonymous.identity = ""
            scenarios.append(Scenario(f"{label} authentication", "A protected operation requires authentication.",
                                      [deepcopy(step), anonymous], "authentication",
                                      {"denied": [401, 403]}))
        if operation.body_schema is not None:
            rejected = [int(s) for s in operation.responses if s in {"400", "422"}]
            if rejected:
                for mutation, bad_body in invalid_bodies(body, operation.body_schema):
                    bad = deepcopy(step)
                    bad.body = bad_body
                    scenarios.append(Scenario(f"{label} {mutation}", "Invalid input is rejected.",
                                              [deepcopy(step), bad], "negative", {"rejected": rejected}))
    operations = {op.name: op for op in description.operations}
    for rule in settings.ownership:
        try:
            create = operations[rule["create"]]
            read = operations[rule["read"]]
            identify = operations[rule["identify"]]
            owner, other = rule["owner"], rule["other"]
            if owner == other or owner not in settings.identities or other not in settings.identities:
                raise ValueError("two distinct configured identities are required")
            if any(op.method not in settings.methods for op in (create, read, identify)):
                raise ValueError("a required method is outside configured scope")
            if create.method != "POST" or read.method != "GET" or identify.method != "GET":
                raise ValueError("ownership requires POST create and GET read/identify operations")
            if "{" in create.path or "{" in identify.path:
                raise ValueError("create and identify paths must not require path values")
            params = re.findall(r"\{([^}]+)\}", read.path)
            if len(params) != 1:
                raise ValueError("read must have exactly one path parameter")
            parameter = params[0]
            body = rule.get("body")
            if body is None:
                body = example(create.body_schema) if create.body_schema else None
            if create.body_schema and not valid(body, create.body_schema):
                raise ValueError("create body does not match its schema")
            steps = [
                Step("GET", identify.path, owner),
                Step("GET", identify.path, other),
                Step("POST", create.path, owner, body=body,
                     capture={parameter: rule.get("created_id_pointer", "/id")}),
                Step("GET", read.path, owner),
                Step("GET", read.path, other),
            ]
            scenarios.append(Scenario(rule.get("name", f"{read.name} ownership"),
                rule.get("policy", "Only the owner may read the created resource."), steps, "ownership",
                {"identity_pointer": rule.get("identity_pointer", "/id"),
                 "resource_pointer": rule.get("read_id_pointer", "/id"),
                 "created_pointer": rule.get("created_id_pointer", "/id"),
                 "denied": rule.get("denied", [403, 404])}))
        except (KeyError, ValueError, TypeError) as exc:
            skipped.append(f"Ownership rule: {exc}")
    for rule in settings.scenarios:
        try:
            scenario = Scenario.from_dict(rule)
            if any(step.method.upper() not in settings.methods for step in scenario.steps):
                raise ValueError("a method is outside configured scope")
            scenarios.append(scenario)
        except (KeyError, ValueError, TypeError) as exc:
            skipped.append(f"Configured scenario: {exc}")
    return TestPlan(scenarios, skipped)
