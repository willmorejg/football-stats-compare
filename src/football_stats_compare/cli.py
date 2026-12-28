"""Command line entry point."""

import argparse
import sys
from collections.abc import Sequence
from importlib.metadata import version

from football_stats_compare.commands import COMMANDS, add_data_dir_option
from football_stats_compare.errors import FootballStatsError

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
    subparsers = parser.add_subparsers(title="commands", metavar="<command>")
    for command in COMMANDS:
        subparser = subparsers.add_parser(command.name, help=command.summary)
        add_data_dir_option(subparser)
        command.configure(subparser)
        subparser.set_defaults(command=command)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line interface and return the exit code."""
    parser = build_parser()
    options = parser.parse_args(argv)
    if "command" not in options:
        parser.print_help()
        return 0
    try:
        options.command.execute(options)
    except FootballStatsError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0
