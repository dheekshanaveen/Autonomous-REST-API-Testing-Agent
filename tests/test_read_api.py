"""Check API descriptions and scan settings."""

import pytest
import yaml

from api_tester.read_api import describe, inspect_api, read_document, resolve
from api_tester.settings import identity_headers, load_settings


def test_inspect_resolves_local_schema(tmp_path):
    document = {
        "openapi": "3.1.0",
        "components": {"schemas": {"Item": {"type": "object", "required": ["name"],
                                           "properties": {"name": {"type": "string"}}}}},
        "paths": {"/items": {"post": {
            "operationId": "createItem",
            "requestBody": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/Item"}}}},
            "responses": {"201": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/Item"}}}}},
        }}},
    }
    path = tmp_path / "api.yaml"
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    result = inspect_api(str(path))
    assert not result.warnings
    assert result.operations[0].name == "createItem"
    assert result.operations[0].body_schema["required"] == ["name"]
    assert result.operations[0].responses["201"]["type"] == "object"


def test_unsupported_reference_is_reported():
    result = describe({"openapi": "3.0.3", "paths": {
        "/broken": {"get": {"responses": {"200": {"$ref": "other.yaml#/response"}}}},
        "/ok": {"get": {"responses": {"200": {"description": "OK"}}}},
    }})
    assert [operation.path for operation in result.operations] == ["/ok"]
    assert "reference" in result.warnings[0]


def test_recursive_reference_and_remote_scope_rejected():
    with pytest.raises(ValueError, match="recursive"):
        resolve({"$ref": "#/a"}, {"a": {"$ref": "#/a"}})
    with pytest.raises(ValueError, match="allowed API origin"):
        read_document("https://example.com/openapi.json", "http://localhost:8000")


def test_settings_validate_scope_and_resolve_environment(tmp_path, monkeypatch):
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump({
        "authorized": True, "base_url": "http://localhost:8000", "spec": "api.yaml",
        "identities": {"owner": {"Authorization": "env:TEST_AUTH"}},
    }), encoding="utf-8")
    monkeypatch.setenv("TEST_AUTH", "Bearer example")
    settings = load_settings(path)
    assert settings.spec == str(tmp_path / "api.yaml")
    assert identity_headers(settings, "owner") == {"Authorization": "Bearer example"}
    with pytest.raises(ValueError, match="Unknown identity"):
        identity_headers(settings, "missing")


def test_authorization_required(tmp_path):
    path = tmp_path / "settings.yaml"
    path.write_text("base_url: http://localhost:8000\n", encoding="utf-8")
    with pytest.raises(ValueError, match="authorized"):
        load_settings(path)
