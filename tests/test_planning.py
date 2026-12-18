"""Check schema examples and bounded test generation."""

import pytest

from api_tester.plan_tests import boundary_bodies, build_plan, example, invalid_bodies, valid
from api_tester.read_api import describe
from api_tester.settings import Settings


def test_examples_and_mutations():
    schema = {"type": "object", "required": ["quantity", "name"],
              "properties": {"quantity": {"type": "integer", "minimum": 1},
                             "name": {"type": "string", "minLength": 2}},
              "additionalProperties": False}
    body = example(schema)
    assert valid(body, schema)
    mutations = dict(invalid_bodies(body, schema))
    assert "missing quantity" in mutations
    assert "below minimum quantity" in mutations
    assert all(not valid(value, schema) for value in mutations.values())


def test_plan_skips_unknown_path_and_requires_allowed_method():
    description = describe({"openapi": "3.1.0", "paths": {
        "/products/{id}": {"get": {"responses": {"200": {"description": "OK"}}}},
        "/products": {"get": {"responses": {"200": {"description": "OK"}}},
                      "post": {"responses": {"201": {"description": "Created"}}}},
    }})
    settings = Settings("api.yaml", "http://localhost", ["/"], ["GET"], {}, [], [], 10, 2)
    plan = build_plan(description, settings)
    assert len(plan.scenarios) == 1
    assert any("path value" in item for item in plan.skipped)
    assert any("outside configured scope" in item for item in plan.skipped)


def test_impossible_schema_is_reported():
    with pytest.raises(ValueError):
        example({"type": "string", "minLength": 4, "maxLength": 2})


def test_nested_invalid_and_valid_boundaries():
    schema = {"type": "object", "required": ["quantity"], "properties": {
        "quantity": {"type": "integer", "minimum": 1, "maximum": 5}}}
    body = {"quantity": 1}
    assert any(name == "above maximum quantity" for name, _ in invalid_bodies(body, schema))
    assert any(value == {"quantity": 5} for _, value in boundary_bodies(body, schema))


def test_ownership_uses_operation_names_and_returned_id():
    description = describe({"openapi": "3.1.0", "paths": {
        "/who": {"get": {"operationId": "who", "responses": {"200": {}}}},
        "/things": {"post": {"operationId": "add", "responses": {"201": {}}}},
        "/things/{thing}": {"get": {"operationId": "fetch", "responses": {"200": {}}}},
    }})
    settings = Settings("api.yaml", "http://localhost", ["/"], ["GET", "POST"],
                        {"one": {}, "two": {}},
                        [{"create": "add", "read": "fetch", "identify": "who", "owner": "one", "other": "two"}],
                        [], 50, 2)
    plan = build_plan(description, settings)
    scenario = next(item for item in plan.scenarios if item.check == "ownership")
    assert scenario.steps[2].capture == {"thing": "/id"}
    assert scenario.steps[4].identity == "two"

def test_openapi_link_captures_response_id():
    description = describe({"openapi": "3.1.0", "paths": {
        "/create": {"post": {"operationId": "create", "responses": {"201": {
            "description": "Created", "links": {"read": {
                "operationId": "read", "parameters": {"path.id": "$response.body#/id"}}}}}}},
        "/things/{id}": {"get": {"operationId": "read", "parameters": [
            {"name": "id", "in": "path", "required": True, "schema": {"type": "string"}}],
            "responses": {"200": {"description": "OK"}}}}
    }})
    settings = Settings("api.yaml", "http://localhost", ["/"], ["GET", "POST"], {}, [], [], 20, 2)
    plan = build_plan(description, settings)
    linked = next(s for s in plan.scenarios if s.name == "create link read")
    assert linked.steps[0].capture == {"id": "/id"}
    assert 201 in linked.steps[0].expect_status
    assert linked.steps[1].path == "/things/{id}"
    assert linked.steps[1].query == {}
