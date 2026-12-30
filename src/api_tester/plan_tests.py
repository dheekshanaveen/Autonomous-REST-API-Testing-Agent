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
    def mutations(value: Any, rule: dict[str, Any], depth: int = 0):
        if depth > 6 or not isinstance(rule, dict):
            return
        yield "wrong type", 123 if isinstance(value, str) else "wrong"
        if "enum" in rule or "const" in rule:
            yield "outside allowed values", "__invalid_enum_value__"
            yield "outside allowed values number", -999999
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            for bound, delta, label in (("minimum", -1, "below minimum"), ("maximum", 1, "above maximum"),
                                         ("exclusiveMinimum", 0, "at exclusive minimum"),
                                         ("exclusiveMaximum", 0, "at exclusive maximum")):
                if isinstance(rule.get(bound), (int, float)):
                    yield label, rule[bound] + delta
        if isinstance(value, str):
            if rule.get("minLength", 0) > 0:
                yield "too short", ""
            if isinstance(rule.get("maxLength"), int) and rule["maxLength"] < 1024:
                yield "too long", "x" * (rule["maxLength"] + 1)
        if isinstance(value, list):
            if rule.get("minItems", 0) > 0:
                yield "too few items", []
            if isinstance(rule.get("maxItems"), int) and rule["maxItems"] < 100 and value:
                yield "too many items", [deepcopy(value[0]) for _ in range(rule["maxItems"] + 1)]
            if value:
                for label, changed in mutations(value[0], rule.get("items", {}), depth + 1):
                    yield f"item 0 {label}", [changed, *deepcopy(value[1:])]
        if isinstance(value, dict):
            for key in rule.get("required", []):
                if key in value:
                    changed = deepcopy(value)
                    del changed[key]
                    yield f"missing {key}", changed
            if rule.get("additionalProperties") is False:
                yield "extra field", {**value, "unexpected_test_field": True}
            for key, item in list(value.items())[:20]:
                prop = rule.get("properties", {}).get(key, {})
                for label, changed in mutations(item, prop, depth + 1):
                    yield f"{label} {key}", {**deepcopy(value), key: changed}
    seen = set()
    for name, changed in mutations(body, schema):
        marker = repr(changed)
        if marker not in seen and not valid(changed, schema):
            seen.add(marker)
            candidates.append((name, changed))
            if len(candidates) >= 30:
                break
    return candidates


def boundary_bodies(body: Any, schema: dict[str, Any]) -> list[tuple[str, Any]]:
    """Try a small set of valid boundaries, changing one top-level field."""
    candidates = []
    fields = schema.get("properties", {}) if isinstance(body, dict) else {"": schema}
    for key, rule in list(fields.items())[:20]:
        if not isinstance(rule, dict) or (key and key not in body):
            continue
        values = list(rule.get("enum", []))[:4]
        for bound in ("minimum", "maximum"):
            if isinstance(rule.get(bound), (int, float)):
                values.append(rule[bound])
        for bound in ("minLength", "maxLength"):
            if isinstance(rule.get(bound), int) and 0 <= rule[bound] <= 1024:
                values.append("x" * rule[bound])
        for value in values:
            changed = {**body, key: value} if key else value
            if changed != body and valid(changed, schema) and all(changed != old for _, old in candidates):
                candidates.append((f"boundary {key or 'body'} {len(candidates) + 1}", changed))
                if len(candidates) >= 8:
                    return candidates
    return candidates


def build_plan(description: ApiDescription, settings: Settings) -> TestPlan:
    scenarios: list[Scenario] = []
    skipped = list(description.warnings)
    first_identity = next(iter(settings.identities), "")
    for operation in description.operations:
        label = operation.name
        if operation.method not in settings.methods:
            skipped.append(f"{label}: method outside configured scope.")
            continue
        if not any(prefix == "/" or operation.path == prefix.rstrip("/") or
                   operation.path.startswith(prefix.rstrip("/") + "/") for prefix in settings.allowed_paths):
            skipped.append(f"{label}: path outside configured scope.")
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
            for label, good_body in boundary_bodies(body, operation.body_schema):
                variant = deepcopy(step)
                variant.body = good_body
                scenarios.append(Scenario(f"{operation.name} {label}",
                                          "Boundary response follows the API description.", [variant]))
            rejected = [int(s) for s in operation.responses if s in {"400", "422"}]
            if rejected:
                for mutation, bad_body in invalid_bodies(body, operation.body_schema):
                    bad = deepcopy(step)
                    bad.body = bad_body
                    scenarios.append(Scenario(f"{label} {mutation}", "Invalid input is rejected.",
                                              [deepcopy(step), bad], "negative", {"rejected": rejected}))
    operations = {op.name: op for op in description.operations}
    controls = {s.name: s.steps[0] for s in scenarios if s.check == "contract"}
    for source in description.operations:
        for link_name, link in source.links.items():
            try:
                target = operations[link["operationId"]]
                control = controls.get(f"{source.name} contract")
                if not control or target.method not in settings.methods:
                    raise ValueError("source or target is outside the generated scope")
                parameters = link.get("parameters", {})
                captures, query = {}, {}
                for key, value in parameters.items():
                    key = key.split(".")[-1]
                    if isinstance(value, str) and value.startswith("$response.body#"):
                        captures[key] = value[len("$response.body#"):]
                        query[key] = "{{" + key + "}}"
                    elif isinstance(value, str) and value.startswith("$"):
                        raise ValueError("unsupported link expression")
                    else:
                        query[key] = value
                path_keys = set(re.findall(r"\{([^}]+)\}", target.path))
                if not path_keys <= set(captures):
                    raise ValueError("path parameters need response-body links")
                for key in path_keys:
                    query.pop(key, None)
                for parameter in target.parameters:
                    if not parameter.get("required"):
                        continue
                    key = parameter["name"]
                    if parameter.get("in") == "path" and key in path_keys:
                        continue
                    if parameter.get("in") == "query":
                        if key not in query:
                            query[key] = example(parameter.get("schema", {}))
                    else:
                        raise ValueError("required parameter is unsupported")
                identity = control.identity
                if target.security and all(bool(s) for s in target.security):
                    identity = identity or first_identity
                    if not identity:
                        raise ValueError("target requires an identity")
                first = deepcopy(control)
                first.capture = captures
                first.expect_status = list(range(200, 300))
                body = example(target.body_schema) if target.body_schema is not None else None
                last = Step(target.method, target.path, identity, query, body,
                            response_schemas=target.responses)
                scenarios.append(Scenario(f"{source.name} link {link_name}",
                                          "Linked response follows the API description.", [first, last]))
            except (KeyError, TypeError, ValueError, AttributeError) as exc:
                skipped.append(f"Link {source.name}/{link_name}: {exc}")
    for rule in settings.idempotency:
        try:
            op = operations[rule["operation"]]
            if op.method != "POST" or op.method not in settings.methods or "{" in op.path:
                raise ValueError("requires an in-scope POST without path parameters")
            identity = rule.get("identity", "")
            if identity and identity not in settings.identities:
                raise ValueError("unknown identity")
            if op.security and all(bool(s) for s in op.security) and not identity:
                raise ValueError("an identity is required")
            body = rule["body"] if "body" in rule else example(op.body_schema) if op.body_schema else None
            if op.body_schema and not valid(body, op.body_schema):
                raise ValueError("body does not match the schema")
            header = rule.get("header", "Idempotency-Key")
            if header.lower() not in {"idempotency-key", "x-idempotency-key"}:
                raise ValueError("unsupported idempotency header")
            key = rule["key"]
            if not isinstance(key, str) or not key:
                raise ValueError("a test idempotency key is required")
            step = Step("POST", op.path, identity, body=body, headers={header: key})
            scenarios.append(Scenario(f"{op.name} idempotency", "Repeated requests return the same resource.",
                                      [deepcopy(step), step], "idempotency",
                                      {"pointer": rule.get("id_pointer", "/id")}))
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            skipped.append(f"Idempotency rule: {exc}")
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
