"""Command-line entry point for the API tester."""

import argparse
import json
import sys

import httpx
import yaml

from api_tester import __version__
from api_tester.read_api import inspect_api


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
    args = parser.parse_args()
    if args.command == "inspect":
        try:
            print(json.dumps(inspect_api(args.spec, args.base_url).to_dict(), indent=2))
            return 0
        except (OSError, ValueError, httpx.HTTPError, yaml.YAMLError) as exc:
            print(f"Cannot inspect API: {exc}", file=sys.stderr)
            return 2
    parser.print_help()
    return 0
