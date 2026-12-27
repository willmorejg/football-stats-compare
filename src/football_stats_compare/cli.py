"""Command line entry point."""

import argparse
from collections.abc import Sequence
from importlib.metadata import version

PROGRAM_NAME = "football-stats-compare"


def build_parser() -> argparse.ArgumentParser:
    """Build the command line parser."""
    parser = argparse.ArgumentParser(
        prog=PROGRAM_NAME,
        description="Compare NFL teams to predict the winner of a game.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version(PROGRAM_NAME)}"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    """Run the command line interface."""
    parser = build_parser()
    parser.parse_args(argv)
    parser.print_help()
