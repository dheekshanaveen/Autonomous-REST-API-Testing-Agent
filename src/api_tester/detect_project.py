"""Read local project clues without importing the application or contacting services."""

import ast
import json
from pathlib import Path
import re
import stat
import tomllib

import yaml

from api_tester.read_api import METHODS

IGNORE = {"node_modules", "venv", "env", "__pycache__", "dist", "build", "out",
          "vendor", "fixtures", "examples", "coverage", "reports", "target", "tests", "test", "site-packages"}
LANGUAGES = {".py": "Python", ".ipynb": "Jupyter", ".js": "JavaScript", ".mjs": "JavaScript",
             ".cjs": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
             ".jsx": "JavaScript", ".java": "Java", ".go": "Go", ".cs": "C#"}
MAX_BYTES = 512_000
IDENTIFIER = re.compile(r"[a-zA-Z_]\w{0,63}")
ROUTE = re.compile(r"/[a-zA-Z0-9_./:{}*<>-]{0,200}")
VERBS = "|".join(sorted(METHODS))
JS_ROUTE = re.compile(
    rf"""(?m)^\s*(\w+)\.({VERBS})\s*\(\s*['"](/[^'"\n]*)['"]""")


def files(root, warnings):
    pending = [root]
    remaining = 20_000_000
    visited = 0
    while pending:
        folder = pending.pop(0)
        try:
            children = sorted(folder.iterdir(), key=lambda item: item.name.lower())
        except OSError:
            warnings.add("Some directories could not be read.")
            continue
        for path in children:
            visited += 1
            if visited > 10000 or remaining <= 0:
                warnings.add("Reached the local inspection limit. Select a smaller folder for more detail.")
                return
            name = path.name.lower()
            if name.startswith(".") or name in IGNORE or name.endswith((".min.js", ".d.ts", "lock.json")):
                continue
            try:
                info = path.lstat()
                if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    continue
                if stat.S_ISDIR(info.st_mode):
                    pending.append(path)
                    continue
                if not stat.S_ISREG(info.st_mode):
                    continue
                if path.suffix.lower() not in {*LANGUAGES, ".yaml", ".yml", ".json"} and name not in {
                        "requirements.txt", "pyproject.toml", "dockerfile", "pom.xml", "go.mod"}:
                    continue
                if info.st_size > MAX_BYTES:
                    warnings.add("Files larger than 512 KB were skipped.")
                    continue
                remaining -= info.st_size
                with path.open("rb") as handle:
                    source = handle.read(MAX_BYTES).decode("utf-8-sig")
                yield path.relative_to(root).as_posix(), source
            except (OSError, UnicodeError):
                warnings.add("Some files could not be read as UTF-8.")


def literal(node, key, default=None):
    value = next((arg.value for arg in node.keywords if arg.arg == key), None)
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return value.value
    return default


def python_routes(source, file, found, add):
    tree = ast.parse(source)
    prefixes = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            call = node.value
            kind = getattr(call.func, "id", getattr(call.func, "attr", ""))
            name = getattr(node.targets[0], "id", "")
            if kind in {"FastAPI", "Flask", "APIRouter", "Blueprint"}:
                prefixes[name] = literal(call, "prefix", literal(call, "url_prefix", ""))
                if kind in {"FastAPI", "Flask"}:
                    found["frameworks"].add(kind)
                    found["entry_points"].add(file)
                    module = file[:-3].replace("/", ".")
                    if all(part.isidentifier() for part in module.split(".")) and name:
                        found["start_hints"].add(f"python -m uvicorn {module}:{name}" if kind == "FastAPI"
                                                 else f"python -m flask --app {module}:{name} run")
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
                continue
            owner = getattr(dec.func.value, "id", "")
            method = dec.func.attr
            if owner not in prefixes or method not in METHODS | {"route", "api_route"}:
                continue
            route = dec.args[0].value if dec.args and isinstance(dec.args[0], ast.Constant) else literal(dec, "path")
            if not isinstance(route, str):
                found["warnings"].add("Some dynamic routes could not be resolved.")
                continue
            methods = [method] if method in METHODS else ["get"]
            for kw in dec.keywords:
                if kw.arg == "methods":
                    methods = [v.value.lower() for v in getattr(kw.value, "elts", [])
                               if isinstance(v, ast.Constant) and isinstance(v.value, str)]
            inputs = [a.arg for a in node.args.args + node.args.kwonlyargs if a.arg not in {"self", "request", "db"}]
            for verb in methods:
                add(verb, prefixes[owner] + route, file, dec.lineno, inputs)


def javascript_routes(source, file, found, add):
    if not re.search(r"""(?:require\s*\(\s*|from\s+)['"](?:express|fastify)['"]""", source):
        return
    found["frameworks"].add("Fastify" if re.search(r"""['"]fastify['"]""", source) else "Express")
    if re.search(r"\w+\.listen\s*\(", source):
        found["entry_points"].add(file)
        if file.endswith((".js", ".mjs", ".cjs")) and re.fullmatch(r"[\w./-]+", file) and not file.startswith("-"):
            found["start_hints"].add("node " + file)
    matches = list(JS_ROUTE.finditer(source))
    for i, match in enumerate(matches):
        owner, method, route = match.groups()
        if owner.lower() in {"axios", "http", "https", "client", "request", "res"}:
            continue
        end = matches[i+1].start() if i+1 < len(matches) else len(source)
        body = source[match.end():min(end, match.end()+5000)]
        fields = re.findall(r"\breq\.(?:body|query|params)\.(\w+)", body)
        for group in re.findall(r"\{([\w,\s]{1,256})\}\s*=\s*req\.(?:body|query|params)", body):
            fields.extend(item.strip() for item in group.split(","))
        add(method, route, file, source.count("\n", 0, match.start(1))+1, fields)


def document(source, file, found, add):
    if not re.search(r"""(?m)["']?(?:openapi|base_url)["']?\s*:""", source):
        return
    if file.lower().endswith(".json"):
        doc = json.loads(source)
    else:
        # Skip YAML aliases and merge keys before constructing nested objects.
        for token in yaml.scan(source):
            if isinstance(token, (yaml.tokens.AliasToken, yaml.tokens.AnchorToken)):
                found["warnings"].add("A YAML document with anchors was skipped.")
                return
        doc = yaml.safe_load(source)
    if not isinstance(doc, dict):
        return
    if {"spec", "base_url", "authorized"} <= doc.keys():
        found["settings"].add(file)
    if not str(doc.get("openapi", "")).startswith("3.") or not isinstance(doc.get("paths"), dict):
        return
    found["openapi"].add(file)
    for route, operations in doc["paths"].items():
        if not isinstance(operations, dict):
            continue
        for verb in METHODS & operations.keys():
            op = operations[verb]
            if not isinstance(op, dict):
                continue
            params = op.get("parameters")
            fields = [p.get("name") for p in params if isinstance(p, dict)] if isinstance(params, list) else []
            schema = op
            for key in ("requestBody", "content", "application/json", "schema", "properties"):
                schema = schema.get(key) if isinstance(schema, dict) else None
            if isinstance(schema, dict):
                fields.extend(schema)
            add(verb, route, file, None, fields)
            if op.get("security") or doc.get("security"):
                found["access_hints"].add("OpenAPI security declarations")


def describe(routes):
    words = set(re.findall("[a-z]+", " ".join(r["path"] for r in routes).lower()))
    tasks = []
    if words & {"chat", "ask", "conversation", "messages"}:
        tasks.append("handle chat messages")
    if words & {"apply", "applications"}:
        tasks.append("receive applications")
    if "kyc" in words:
        tasks.append("verify identity")
    if "ocr" in words:
        tasks.append("extract text from documents")
    if "income" in words:
        tasks.append("check income")
    if words & {"catalog", "items", "products"}:
        tasks.append("work with catalog items")
    if words & {"orders", "cart", "checkout"}:
        tasks.append("manage shopping or orders")
    if words & {"login", "auth", "logout", "signin"}:
        tasks.append("handle sign-in or account sessions")
    if words & {"health", "healthz"}:
        tasks.append("report service health")
    if tasks:
        return "The detected routes suggest this project can " + (", ".join(tasks[:-1]) + " and " if len(tasks) > 1 else "") + tasks[-1] + "."
    if routes:
        paths = sorted({r["path"] for r in routes})
        return "API operations were found for " + ", ".join(paths[:5]) + ". The business purpose needs review."
    return "No supported REST routes were identified. The project's purpose could not be established from routes."


def detect_project(folder):
    root = Path(folder).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Choose a project folder.")
    found = {key: set() for key in ("languages", "frameworks", "entry_points", "start_hints", "openapi",
                                    "settings", "port_hints", "manifests", "access_hints", "services", "warnings")}
    routes = []
    count = 0
    checked = {"Python syntax": 0, "Notebook structure": 0, "Package metadata": 0}
    issues = []
    found["libraries"] = set()
    description = None

    def add(verb, route, file, line, fields):
        if verb not in METHODS or not isinstance(route, str) or not ROUTE.fullmatch(route):
            found["warnings"].add("Some route patterns were skipped.")
            return
        if len(routes) >= 500:
            found["warnings"].add("Showing the first 500 route declarations.")
            return
        routes.append({"method": verb.upper(), "path": route, "file": file, "line": line,
                       "inputs": sorted({v for v in fields if isinstance(v, str) and IDENTIFIER.fullmatch(v)})[:30]})

    for file, source in files(root, found["warnings"]):
        count += 1
        path = Path(file)
        ext = path.suffix.lower()
        if ext in LANGUAGES:
            found["languages"].add(LANGUAGES[ext])
        if path.name.lower() in {"package.json", "requirements.txt", "pyproject.toml", "dockerfile", "pom.xml", "go.mod"}:
            found["manifests"].add(file)
        try:
            if ext == ".ipynb":
                notebook = json.loads(source)
                if not isinstance(notebook, dict) or not isinstance(notebook.get("cells"), list):
                    raise ValueError("Missing notebook cells")
                code = []
                for cell in notebook["cells"]:
                    if not isinstance(cell, dict) or "cell_type" not in cell or "source" not in cell:
                        raise ValueError("Invalid notebook cell")
                    lines = cell["source"]
                    if isinstance(lines, list) and all(isinstance(x, str) for x in lines):
                        lines = "".join(lines)
                    if not isinstance(lines, str):
                        raise ValueError("Invalid notebook source")
                    if cell["cell_type"] == "code":
                        code.append(lines)
                source = "\n".join(code)
                checked["Notebook structure"] += 1
            if path.name == "pyproject.toml":
                metadata = tomllib.loads(source).get("project")
                checked["Package metadata"] += 1
                if file == "pyproject.toml" and isinstance(metadata, dict):
                    description = metadata.get("description")
            if ext in {".yaml", ".yml", ".json"}:
                document(source, file, found, add)
                if path.name == "package.json":
                    package = json.loads(source)
                    if not isinstance(package, dict):
                        raise ValueError("Invalid package")
                    checked["Package metadata"] += 1
                    if file == "package.json" and isinstance(package, dict) and not description:
                        description = package.get("description")
                    scripts = package.get("scripts") if isinstance(package, dict) else None
                    if isinstance(scripts, dict):
                        for script in ("start", "dev"):
                            if script in scripts:
                                found["start_hints"].add(f"npm run {script} (in {path.parent.as_posix()})")
                continue
            # Check imports and dependency declarations, not every string in the source.
            imports = source if ext in {".toml", ".txt"} else "\n".join(
                line for line in source.splitlines()
                if re.match(r"^\s*(?:from |import |(?:const|let|var) .+require\()", line))
            for library in ("sklearn", "scikit-learn", "torch", "tensorflow", "keras", "transformers",
                            "langchain", "langgraph", "crewai", "openai", "pandas", "numpy", "xgboost"):
                if re.search(rf"(?i)\b{library}\b", imports):
                    found["libraries"].add(library)
            for name in ("FastAPI", "Flask", "Django", "Express", "Fastify", "NestJS"):
                if re.search(rf"(?i)\b{name}\b", imports):
                    found["frameworks"].add(name)
            for label, pattern in {"Chroma": "chromadb|chromaclient", "Groq": "groq|groq-sdk",
                                   "Gemini": "gemini|google.generativeai", "SQLite": "sqlite3?",
                                   "PostgreSQL": "postgresql|psycopg2", "Ollama": "ollama"}.items():
                if re.search(rf"(?i)\b({pattern})\b", imports):
                    found["services"].add(label)
            for label, pattern in {"Bearer token": "bearer|HTTPBearer", "OAuth": "oauth2?|passport",
                                   "Session": "express-session|SessionMiddleware", "API key": "APIKeyHeader|x-api-key"}.items():
                if re.search(rf"(?i)\b({pattern})\b", imports):
                    found["access_hints"].add(label)
            for port in re.findall(r"(?:\bPORT\s*(?:=|\|\|)\s*|\.listen\(\s*|\bport\s*=\s*)(\d{2,5})\b", source):
                if 0 < int(port) <= 65535:
                    found["port_hints"].add(f"{port} ({file})")
            if ext == ".py":
                python_routes(source, file, found, add)
                checked["Python syntax"] += 1
            elif ext in {".js", ".ts", ".mjs", ".cjs"}:
                javascript_routes(source, file, found, add)
        except (SyntaxError, ValueError, RecursionError, OverflowError, yaml.YAMLError) as exc:
            location = f":{exc.lineno}" if getattr(exc, "lineno", None) else ""
            issues.append(f"{file}{location} ({type(exc).__name__})")
            found["warnings"].add(f"Could not parse {file}.")
    if len(found["entry_points"]) > 1:
        found["warnings"].add("Several possible servers were found. Check which one serves the routes you want.")
    if not found["openapi"]:
        found["warnings"].add("No local OpenAPI 3 file found." + (
            " FastAPI often serves /openapi.json when running." if "FastAPI" in found["frameworks"] else ""))
    if not found["settings"]:
        found["warnings"].add("No settings found. Full scans require settings. Local GET checks can run without them.")
    summary = describe(routes)
    if not routes and found["libraries"]:
        summary = "Uses " + ", ".join(sorted(found["libraries"])) + ". No supported REST routes found."
    if isinstance(description, str) and re.fullmatch(r"[\w ,.'()!+-]{5,240}", description) and not re.search(
            r"(?i)password|secret|token|api.?key|bearer|[\w-]{32,}", description):
        summary = "Project description: " + description.strip().rstrip(".") + "."
        if routes:
            summary += " " + describe(routes)
        else:
            summary += " No supported REST routes were identified."
    choices = sorted({r["path"] for r in routes if r["method"] == "GET" and
                      re.fullmatch(r"/[a-zA-Z0-9_./-]*", r["path"]) and "//" not in r["path"]
                      and not {".", ".."}.intersection(r["path"].split("/"))})
    return {"file_checks": checked, "parse_issues": issues, "local_get_paths": choices,
            "name": root.name, "files_read": count, "summary": summary,
            "routes": routes, **{key: sorted(values) for key, values in found.items()}}
