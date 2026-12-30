"""Command-line entry point for the API tester."""

import argparse
import json
import sys
from pathlib import Path

import httpx
import yaml

from api_tester import __version__
from api_tester.read_api import inspect_api
from api_tester.settings import Settings, load_settings
from api_tester.plan_tests import build_plan
from api_tester.run_requests import redact
from api_tester.scan_api import run_plan
from api_tester.data_types import Scenario, Step, TestPlan
from api_tester.write_reports import write_setup_report, write_overview
from api_tester.detect_project import detect_project
from api_tester.import_project import prepare_project


def main() -> int:
    """Read command-line arguments and return the process exit code."""
    parser = argparse.ArgumentParser(
        prog="api-tester",
        description="Local REST API testing and reporting.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command")
    detect = commands.add_parser("detect", help="Inspect a folder, ZIP or public GitHub repository without running its code")
    detect.add_argument("folder", nargs="?", default=".", help="Project folder, ZIP file or GitHub repository root URL")
    detect.add_argument("--projects-dir", default=str(Path.home() / ".api-tester" / "projects"),
                        help="Storage for imported ZIP and GitHub project copies")
    detect.add_argument("--output", help="Write project.html and project.json here")
    local = commands.add_parser("local", help="Check selected GET routes on your running loopback server")
    local.add_argument("folder")
    local.add_argument("--port", required=True, type=int)
    local.add_argument("--allow-get", action="append", required=True, metavar="PATH")
    local.add_argument("--output", default="reports/local")
    local.add_argument("--progress", action="store_true")
    setup = commands.add_parser("prepare-settings", help="Create scoped GET scan settings from OpenAPI")
    setup.add_argument("--spec", required=True, help="Local OpenAPI file or same-origin URL")
    setup.add_argument("--base-url", required=True, help="Authorized running API origin")
    setup.add_argument("--allow-get", action="append", required=True, metavar="PATH")
    setup.add_argument("--output", required=True, help="New settings file; existing files are never overwritten")
    setup.add_argument("--confirm-authorized", action="store_true", required=True,
                       help="Confirm you are authorized to test the target and selected path prefixes")
    inspect = commands.add_parser("inspect", help="List operations in an OpenAPI description")
    inspect.add_argument("spec", help="Local OpenAPI file or allowed URL")
    inspect.add_argument("--base-url", help="Allowed origin for a specification URL")
    scan = commands.add_parser("scan", help="Generate and execute a bounded API scan")
    scan.add_argument("--config", required=True, help="Path to scan settings")
    scan.add_argument("--output", default="reports/latest", help="Report directory")
    scan.add_argument("--dry-run", action="store_true", help="Print the generated plan without executing requests")
    scan.add_argument("--minimize", action="store_true", help="Try to shorten confirmed findings within the request budget")
    scan.add_argument("--ai", action="store_true", help="Send schema outlines to the configured AI provider for optional variations")
    scan.add_argument("--progress", action="store_true", help="Print each completed check and its result")
    replay = commands.add_parser("replay", help="Run a saved plan against a configured target")
    replay.add_argument("--config", required=True)
    replay.add_argument("--plan", required=True)
    replay.add_argument("--output", default="reports/replay")
    replay.add_argument("--progress", action="store_true", help="Print each completed check and its result")
    for action in (scan, replay):
        action.add_argument("--project", help="Include the local source folder overview in the report")
    dashboard = commands.add_parser("dashboard", help="Start the local browser dashboard")
    dashboard.add_argument("--port", type=int, default=8765)
    dashboard.add_argument("--open", action="store_true", help="Open the dashboard in your browser")
    args = parser.parse_args()
    if args.command == "prepare-settings":
        try:
            from api_tester.prepare_scan import prepare_scan
            print(json.dumps(prepare_scan(args.spec, args.base_url, args.allow_get, args.output), indent=2))
            return 0
        except (OSError, ValueError, httpx.HTTPError, yaml.YAMLError) as exc:
            print(f"Cannot prepare settings: {exc}", file=sys.stderr)
            return 2
    if args.command == "detect":
        try:
            prepared = prepare_project(args.folder, Path(args.projects_dir))
            project = detect_project(prepared["root"])
            project["project_root"] = prepared["root"]
            project["source_kind"] = prepared["kind"]
            project["import_skipped"] = prepared["skipped"]
            if args.output:
                print(project["summary"])
                print(f"Project overview: {write_overview(args.output, project).resolve()}")
            else:
                print(json.dumps(project, indent=2))
            return 0
        except (OSError, ValueError, httpx.HTTPError) as exc:
            print(f"Cannot detect project: {exc}", file=sys.stderr)
            return 2
    if args.command == "local":
        try:
            project = detect_project(args.folder)
            paths = list(dict.fromkeys(args.allow_get))
            if not 1 <= args.port <= 65535 or len(paths) > 20 or not set(paths) <= set(project["local_get_paths"]):
                raise ValueError("Choose a valid port and up to 20 detected, literal GET paths.")
            settings = Settings("", f"http://127.0.0.1:{args.port}", paths, ["GET"], {}, [], [], 2*len(paths), 4)
            plan = TestPlan([Scenario(f"GET {path}", "Local availability only. Expect HTTP 2xx.",
                                      [Step("GET", path)], "availability") for path in paths],
                            ["No response schema, model quality or business logic checks in this mode."])
            def show_local(name, result):
                print(f"{name} - {result}", flush=True)
            code, report = run_plan(settings, plan, args.output, project=project,
                                    on_case=show_local if args.progress else None)
            print(f"Report: {report.resolve()}")
            return code
        except (OSError, ValueError, httpx.HTTPError) as exc:
            print(f"Cannot check local API: {exc}", file=sys.stderr)
            return 2
    if args.command == "dashboard":
        from api_tester.local_dashboard import serve
        try:
            serve(args.port, args.open)
            return 0
        except (OSError, OverflowError) as exc:
            print(f"Cannot start dashboard: {exc}", file=sys.stderr)
            return 2
    if args.command == "inspect":
        try:
            print(json.dumps(inspect_api(args.spec, args.base_url).to_dict(), indent=2))
            return 0
        except (OSError, ValueError, httpx.HTTPError, yaml.YAMLError) as exc:
            print(f"Cannot inspect API: {exc}", file=sys.stderr)
            return 2
    if args.command in {"scan", "replay"}:
        project = None
        try:
            if args.project:
                project = detect_project(args.project)
            settings = load_settings(args.config)
            if args.command == "replay":
                saved = json.loads(Path(args.plan).read_text(encoding="utf-8"))
                if saved.get("replay_ready") is False:
                    raise ValueError("Saved plan contains redacted fields. Review and restore them before replay.")
                plan = TestPlan.from_dict(saved)
            else:
                description = inspect_api(settings.spec, settings.base_url)
                plan = build_plan(description, settings)
                if args.ai:
                    from api_tester.ai_assistant import ChatProvider, add_suggestions
                    add_suggestions(plan, description, ChatProvider())
            if args.command == "scan" and args.dry_run:
                print(json.dumps(redact(plan.to_dict()), indent=2))
                return 0
            completed = 0
            def show_case(name: str, outcome: str) -> None:
                nonlocal completed
                completed += 1
                print(f"[{completed}/{len(plan.scenarios)}] {name} - {outcome}", flush=True)
            code, report = run_plan(settings, plan, args.output, project=project,
                                    minimize=args.command == "scan" and args.minimize,
                                    on_case=show_case if args.progress else None)
            print(f"Report: {report.resolve()}")
            return code
        except (OSError, ValueError, KeyError, TypeError, httpx.HTTPError, yaml.YAMLError) as exc:
            print(f"Cannot scan API: {exc}", file=sys.stderr)
            if not (args.command == "scan" and args.dry_run):
                try:
                    report = write_setup_report(args.output, exc, project)
                    print(f"Setup report: {report.resolve()}", file=sys.stderr)
                except OSError:
                    pass
            return 2
    parser.print_help()
    return 0
