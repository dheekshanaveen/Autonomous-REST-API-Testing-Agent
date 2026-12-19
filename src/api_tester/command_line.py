"""Command-line entry point for the API tester."""

import argparse
import json
import sys
from pathlib import Path

import httpx
import yaml

from api_tester import __version__
from api_tester.read_api import inspect_api
from api_tester.settings import load_settings
from api_tester.plan_tests import build_plan
from api_tester.run_requests import redact
from api_tester.scan_api import run_plan
from api_tester.data_types import TestPlan
from api_tester.write_reports import write_setup_report, write_overview
from api_tester.detect_project import detect_project


def main() -> int:
    """Read command-line arguments and return the process exit code."""
    parser = argparse.ArgumentParser(
        prog="api-tester",
        description="Local REST API testing and reporting.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command")
    detect = commands.add_parser("detect", help="Summarize a local project without running it")
    detect.add_argument("folder", nargs="?", default=".")
    detect.add_argument("--output", help="Write project.html and project.json here")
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
    if args.command == "detect":
        try:
            project = detect_project(args.folder)
            if args.output:
                print(project["summary"])
                print(f"Project overview: {write_overview(args.output, project).resolve()}")
            else:
                print(json.dumps(project, indent=2))
            return 0
        except (OSError, ValueError) as exc:
            print(f"Cannot detect project: {exc}", file=sys.stderr)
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
