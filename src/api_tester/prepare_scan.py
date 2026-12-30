"""Create reviewed, limited scan settings from an existing OpenAPI description."""

from pathlib import Path
import re
from urllib.parse import urlsplit

import yaml

from api_tester.read_api import inspect_api


def prepare_scan(spec: str, base_url: str, paths: list[str], output: str) -> dict:
    """Generate GET-only settings after the caller has confirmed authorization."""
    base_url = base_url.strip().rstrip("/")
    parsed = urlsplit(base_url)
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password
            or parsed.path or parsed.query or parsed.fragment or any(c.isspace() for c in parsed.netloc)):
        raise ValueError("Enter an HTTP(S) server origin without a path, credentials or query.")
    try:
        parsed.port
    except ValueError as exc:
        raise ValueError("Enter a valid server port.") from exc
    parsed_spec = urlsplit(spec)
    if parsed_spec.scheme in {"http", "https"} and (parsed_spec.username or parsed_spec.password or parsed_spec.fragment):
        raise ValueError("The API description URL must not contain credentials or a fragment.")
    # Accessing a remote specification is limited to this same user-selected origin.
    description = inspect_api(spec, base_url)
    selected = list(dict.fromkeys(paths))
    if not selected or len(selected) > 20:
        raise ValueError("Choose between one and twenty GET route prefixes.")
    for path in selected:
        if (path == "/" or not re.fullmatch(r"/[A-Za-z0-9_./-]+", path) or "//" in path
                or {".", ".."}.intersection(path.split("/"))):
            raise ValueError("Choose fixed GET paths other than /; wildcards and parameters need manual settings.")
    documented = {op.path for op in description.operations if op.method == "GET"}
    missing = set(selected) - documented
    if missing:
        raise ValueError("Selected GET paths were not found in the API description: " + ", ".join(sorted(missing)))
    spec_value = spec if parsed_spec.scheme in {"http", "https"} else str(Path(spec).resolve(strict=True))
    config = {"authorized": True, "spec": spec_value, "base_url": base_url,
              "allowed_paths": selected, "methods": ["GET"], "max_requests": 40, "timeout": 5}
    destination = Path(output).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8", newline="\n") as target:
        target.write("# Created after explicit confirmation. Paths allow their child paths too.\n")
        target.write("# Review scope and use a dedicated test server. No credentials or reset are configured.\n")
        yaml.safe_dump(config, target, sort_keys=False, allow_unicode=True)
    return {"settings": str(destination), "base_url": base_url, "allowed_paths": selected,
            "warnings": ["Only GET methods are enabled; selected paths also permit child paths.",
                         "Authentication, ownership rules and resets need separate configuration.",
                         *description.warnings]}
