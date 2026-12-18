"""Read the supported parts of an OpenAPI description."""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
import yaml

from api_tester.data_types import Operation

MAX_SPEC_BYTES = 5_000_000
METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}


@dataclass
class ApiDescription:
    version: str
    operations: list[Operation]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def origin(url: str) -> tuple[str, str | None, int | None]:
    parts = urlsplit(url)
    return parts.scheme.lower(), parts.hostname, parts.port or {"http": 80, "https": 443}.get(parts.scheme)


def read_document(source: str, allowed_origin: str | None = None) -> dict[str, Any]:
    if urlsplit(source).scheme in {"http", "https"}:
        if not allowed_origin or origin(source) != origin(allowed_origin):
            raise ValueError("The specification URL must be on the allowed API origin.")
        with httpx.stream("GET", source, timeout=10, follow_redirects=False) as response:
            response.raise_for_status()
            chunks = bytearray()
            for chunk in response.iter_bytes():
                chunks.extend(chunk)
                if len(chunks) > MAX_SPEC_BYTES:
                    raise ValueError("Specification exceeds the size limit.")
            content = bytes(chunks)
    else:
        path = Path(source)
        if path.stat().st_size > MAX_SPEC_BYTES:
            raise ValueError("Specification exceeds the size limit.")
        content = path.read_bytes()
    document = yaml.safe_load(content)
    if not isinstance(document, dict):
        raise ValueError("The specification must be a JSON or YAML object.")
    return document


def resolve(value: Any, document: dict[str, Any], seen: tuple[str, ...] = (), depth: int = 0) -> Any:
    """Resolve local references and convert common OpenAPI 3.0 schema syntax."""
    if depth > 40:
        raise ValueError("Specification nesting exceeds the supported limit.")
    if isinstance(value, list):
        return [resolve(item, document, seen, depth + 1) for item in value]
    if not isinstance(value, dict):
        return value
    if "$ref" in value:
        ref = value["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/") or ref in seen:
            raise ValueError(f"Unsupported or recursive reference {ref!r}.")
        node: Any = document
        try:
            for part in ref[2:].split("/"):
                node = node[part.replace("~1", "/").replace("~0", "~")]
        except (KeyError, TypeError) as exc:
            raise ValueError(f"Unresolved reference {ref!r}.") from exc
        if not isinstance(node, dict):
            raise ValueError(f"Reference {ref!r} does not point to an object.")
        merged = {**node, **{k: v for k, v in value.items() if k != "$ref"}}
        return resolve(merged, document, (*seen, ref), depth + 1)
    result = {str(k): resolve(v, document, seen, depth + 1) for k, v in value.items()}
    if result.pop("nullable", False) and isinstance(result.get("type"), str):
        result["type"] = [result["type"], "null"]
    for bound in ("Minimum", "Maximum"):
        key = "exclusive" + bound
        if isinstance(result.get(key), bool):
            enabled = result.pop(key)
            ordinary = bound.lower()
            if enabled and ordinary in result:
                result[key] = result.pop(ordinary)
    return result


def describe(document: dict[str, Any]) -> ApiDescription:
    version = str(document.get("openapi", ""))
    if not version.startswith(("3.0.", "3.1.")):
        raise ValueError("Supported OpenAPI versions are 3.0 and 3.1.")
    paths = document.get("paths")
    if not isinstance(paths, dict):
        raise ValueError("The specification must contain a paths object.")
    operations: list[Operation] = []
    warnings: list[str] = []
    names: set[str] = set()
    for path, raw_item in paths.items():
        if not isinstance(path, str) or not path.startswith("/") or not isinstance(raw_item, dict):
            warnings.append(f"Invalid path entry {path!r}.")
            continue
        if "$ref" in raw_item:
            try:
                raw_item = resolve(raw_item, document)
            except ValueError as exc:
                warnings.append(f"{path}: {exc}")
                continue
        for method, raw_operation in raw_item.items():
            if str(method).lower() not in METHODS:
                continue
            try:
                item = raw_item
                operation = resolve(raw_operation, document)
                if not isinstance(operation, dict):
                    raise ValueError("Operation must be an object.")
                name = operation.get("operationId") or f"{str(method).upper()} {path}"
                if name in names:
                    raise ValueError(f"Duplicate operation identifier {name!r}.")
                parameters = [*resolve(item.get("parameters", []), document), *operation.get("parameters", [])]
                body = operation.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
                responses = {}
                links = {}
                for status, response in operation.get("responses", {}).items():
                    if not isinstance(response, dict):
                        continue
                    responses[str(status)] = response.get("content", {}).get("application/json", {}).get("schema")
                    links.update(response.get("links", {}))
                operations.append(Operation(str(name), str(method).upper(), path, parameters, body,
                                            responses, operation.get("security", document.get("security", [])), links))
                names.add(str(name))
            except (ValueError, TypeError, AttributeError, KeyError) as exc:
                warnings.append(f"{str(method).upper()} {path}: {exc}")
    return ApiDescription(version, operations, warnings)


def inspect_api(source: str, allowed_origin: str | None = None) -> ApiDescription:
    return describe(read_document(source, allowed_origin))
