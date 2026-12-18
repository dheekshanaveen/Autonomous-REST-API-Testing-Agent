"""Load and validate local scan settings."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
import os
import re

import yaml


@dataclass
class Settings:
    spec: str
    base_url: str
    allowed_paths: list[str]
    methods: list[str]
    identities: dict[str, dict[str, str]]
    ownership: list[dict[str, Any]]
    scenarios: list[dict[str, Any]]
    max_requests: int
    timeout: float
    reset_path: str | None = None
    reset_identity: str = ""
    idempotency: list[dict[str, Any]] = field(default_factory=list)


def load_settings(path: str | Path) -> Settings:
    source = Path(path).resolve()
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("authorized") is not True:
        raise ValueError("Settings must explicitly set authorized: true for the test target.")
    base = str(data.get("base_url", "")).rstrip("/")
    url = urlsplit(base)
    if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password or url.query or url.fragment or url.path:
        raise ValueError("base_url must be an HTTP(S) origin without credentials, path or query.")
    spec = str(data.get("spec", ""))
    if not spec:
        raise ValueError("spec is required.")
    if Path(spec).is_absolute() or not urlsplit(spec).scheme:
        spec = str((source.parent / spec).resolve())
    elif urlsplit(spec).scheme not in {"http", "https"}:
        raise ValueError("spec must be a local file or HTTP(S) URL.")
    paths = data.get("allowed_paths", ["/"])
    if not isinstance(paths, list) or not paths or any(not isinstance(p, str) or not p.startswith("/") or ".." in p for p in paths):
        raise ValueError("allowed_paths must contain absolute path prefixes.")
    methods = [str(m).upper() for m in data.get("methods", ["GET"])]
    if not methods or not set(methods) <= {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}:
        raise ValueError("methods contains an unsupported HTTP method.")
    limit = int(data.get("max_requests", 100))
    timeout = float(data.get("timeout", 5))
    if not 1 <= limit <= 10000 or not 0 < timeout <= 120:
        raise ValueError("max_requests must be 1–10000 and timeout must be 0–120 seconds.")
    identities = data.get("identities", {})
    if not isinstance(identities, dict) or any(not isinstance(h, dict) for h in identities.values()):
        raise ValueError("identities must map names to HTTP headers.")
    for headers in identities.values():
        for key, value in headers.items():
            if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+", key) or not isinstance(value, str) or "\r" in value or "\n" in value:
                raise ValueError("Identity headers must be valid strings.")
    reset = data.get("reset_path")
    if reset is not None and (not isinstance(reset, str) or not reset.startswith("/") or reset.startswith("//")):
        raise ValueError("reset_path must be a relative API path.")
    if reset and data.get("allow_reset") is not True:
        raise ValueError("A reset endpoint requires allow_reset: true.")
    return Settings(spec, base, paths, methods, identities, data.get("ownership", []),
                    data.get("scenarios", []), limit, timeout, reset, str(data.get("reset_identity", "")),
                    data.get("idempotency", []))


def identity_headers(settings: Settings, identity: str) -> dict[str, str]:
    if not identity:
        return {}
    if identity not in settings.identities:
        raise ValueError(f"Unknown identity {identity!r}.")
    result = {}
    for key, value in settings.identities[identity].items():
        if value.startswith("env:"):
            name = value[4:]
            if name not in os.environ:
                raise ValueError(f"Environment variable {name!r} is missing.")
            value = os.environ[name]
        if "\r" in value or "\n" in value:
            raise ValueError("Header values cannot contain newlines.")
        result[key] = value
    return result
