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
from api_tester.run_requests import RequestRunner, redact
from api_tester.repeat_tests import verify
from api_tester.reduce_tests import reduce_case
from api_tester.data_types import TestPlan
from api_tester.write_reports import case_record, write_report


def main() -> int:
    """Read command-line arguments and return the process exit code."""
    parser = argparse.ArgumentParser(
        prog="api-tester",
        description="Local REST API testing and reporting.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command")
    inspect = commands.add_parser("inspect", help="List operations in an OpenAPI description")
    inspect.add_argument("spec", help="Local OpenAPI file or allowed URL")
    inspect.add_argument("--base-url", help="Allowed origin for a specification URL")
    scan = commands.add_parser("scan", help="Generate and execute a bounded API scan")
    scan.add_argument("--config", required=True, help="Path to scan settings")
    scan.add_argument("--output", default="reports/latest", help="Report directory")
    scan.add_argument("--dry-run", action="store_true", help="Print the generated plan without executing requests")
    scan.add_argument("--minimize", action="store_true", help="Try to shorten confirmed findings within the request budget")
    replay = commands.add_parser("replay", help="Run a saved plan against a configured target")
    replay.add_argument("--config", required=True)
    replay.add_argument("--plan", required=True)
    replay.add_argument("--output", default="reports/replay")
    args = parser.parse_args()
    if args.command == "inspect":
        try:
            print(json.dumps(inspect_api(args.spec, args.base_url).to_dict(), indent=2))
            return 0
        except (OSError, ValueError, httpx.HTTPError, yaml.YAMLError) as exc:
            print(f"Cannot inspect API: {exc}", file=sys.stderr)
            return 2
    if args.command in {"scan", "replay"}:
        try:
            settings = load_settings(args.config)
            if args.command == "replay":
                saved = json.loads(Path(args.plan).read_text(encoding="utf-8"))
                if saved.get("replay_ready") is False:
                    raise ValueError("Saved plan contains redacted fields. Review and restore them before replay.")
                plan = TestPlan.from_dict(saved)
            else:
                description = inspect_api(settings.spec, settings.base_url)
                plan = build_plan(description, settings)
            if args.command == "scan" and args.dry_run:
                print(json.dumps(redact(plan.to_dict()), indent=2))
                return 0
            records = []
            with RequestRunner(settings) as runner:
                for scenario in plan.scenarios:
                    case = verify(runner, scenario)
                    if args.command == "scan" and args.minimize:
                        reduce_case(runner, case)
                    records.append(case_record(case))
            report = write_report(args.output, plan, records)
            print(f"Report: {report.resolve()}")
            outcomes = [record["assessment"]["outcome"] for record in records]
            if "confirmed" in outcomes:
                return 1
            return 2 if not outcomes or any(item in outcomes for item in ("inconclusive", "flaky")) else 0
        except (OSError, ValueError, KeyError, TypeError, httpx.HTTPError, yaml.YAMLError) as exc:
            print(f"Cannot scan API: {exc}", file=sys.stderr)
            return 2
    parser.print_help()
    return 0
