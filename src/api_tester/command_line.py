"""Command-line entry point for the API tester."""

import argparse

from api_tester import __version__


def main() -> int:
    """Read command-line arguments and return the process exit code."""
    parser = argparse.ArgumentParser(
        prog="api-tester",
        description="Local REST API testing and reporting.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.parse_args()
    parser.print_help()
    return 0
