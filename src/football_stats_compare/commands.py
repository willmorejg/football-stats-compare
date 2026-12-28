"""The CLI commands (Command). Each one parses its options and runs a service."""

import argparse
from abc import ABC, abstractmethod
from datetime import date
from pathlib import Path
from typing import Final

from football_stats_compare.compare.schedule import GameDay, GameTime, GameWeek
from football_stats_compare.constants import AGAINST_SUFFIX, FIRST_SEASON
from football_stats_compare.ingest.source import NflverseSource
from football_stats_compare.models import (
    Evaluation,
    Prediction,
    QbSummary,
    Score,
    SeasonReport,
)
from football_stats_compare.services.evaluate import EvaluationService
from football_stats_compare.services.ingest import IngestService
from football_stats_compare.services.predict import PredictionService
from football_stats_compare.storage.database import Database

DATABASE_FILE: Final = "football.duckdb"
DOWNLOAD_DIR: Final = "raw"
MISSING: Final = "missing"


def parse_seasons(text: str) -> range:
    """Read one season ("2026") or a range of seasons ("1999-2026")."""
    first, _, last = text.partition("-")
    try:
        seasons = range(int(first), int(last or first) + 1)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"{text!r} is not a season or a range such as 1999-2026"
        ) from None
    if not seasons:
        raise argparse.ArgumentTypeError(f"{text!r} ends before it starts")
    if seasons.start < FIRST_SEASON:
        raise argparse.ArgumentTypeError(f"data starts in {FIRST_SEASON}")
    return seasons


def parse_day(text: str) -> GameDay:
    """Read a date such as 2026-12-31."""
    try:
        return GameDay(date.fromisoformat(text))
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"{text!r} is not a date such as 2026-12-31"
        ) from None


class Command(ABC):
    """One subcommand."""

    name: str
    summary: str

    @abstractmethod
    def configure(self, parser: argparse.ArgumentParser) -> None:
        """Add the command's options."""

    @abstractmethod
    def execute(self, options: argparse.Namespace) -> None:
        """Run the command and print the result."""

    @staticmethod
    def open_database(options: argparse.Namespace) -> Database:
        """Open the database in the chosen data directory."""
        return Database(options.data_dir / DATABASE_FILE)


class IngestCommand(Command):
    """Loads seasons."""

    name = "ingest"
    summary = "download NFL games and team stats"

    def configure(self, parser: argparse.ArgumentParser) -> None:
        """Add the season range."""
        parser.add_argument(
            "--seasons",
            type=parse_seasons,
            required=True,
            help="one season or a range, such as 2026 or 1999-2026",
        )

    def execute(self, options: argparse.Namespace) -> None:
        """Load the seasons, printing a report for each."""
        source = NflverseSource(options.data_dir / DOWNLOAD_DIR)
        with self.open_database(options) as database:
            for report in IngestService(source, database).ingest(options.seasons):
                print(self._describe(report))

    @staticmethod
    def _describe(report: SeasonReport) -> str:
        counts = (
            f"{report.season}: {report.games} games",
            f"{report.stat_rows} stat rows",
            f"{len(report.issues)} issues",
        )
        lines = [", ".join(counts)]
        lines += [f"  {issue.game_id}: {issue.message}" for issue in report.issues]
        return "\n".join(lines)


class PredictCommand(Command):
    """Predicts one game."""

    name = "predict"
    summary = "predict the winner of a game"

    def configure(self, parser: argparse.ArgumentParser) -> None:
        """Add the teams, the time and the site."""
        parser.add_argument("--home", required=True, help="home team, such as KC")
        parser.add_argument("--away", required=True, help="away team, such as BUF")
        parser.add_argument("--season", type=int, help="season, used with --week")
        when = parser.add_mutually_exclusive_group(required=True)
        when.add_argument("--week", type=int, help="week of the season")
        when.add_argument("--date", type=parse_day, help="date, such as 2026-12-31")
        parser.add_argument(
            "--neutral", action="store_true", help="play at a neutral site"
        )
        parser.add_argument("--home-qb", help="home starter, if not the scheduled one")
        parser.add_argument("--away-qb", help="away starter, if not the scheduled one")
        parser.set_defaults(usage_error=parser.error)

    def execute(self, options: argparse.Namespace) -> None:
        """Predict the game and print the comparison."""
        if (options.week is None) != (options.season is None):
            options.usage_error("use --season with --week, or --date alone")
        when: GameTime = options.date or GameWeek(options.season, options.week)
        with self.open_database(options) as database:
            prediction = PredictionService(database).predict(
                options.home,
                options.away,
                when,
                options.neutral,
                home_qb=options.home_qb,
                away_qb=options.away_qb,
            )
        print(self._describe(prediction))

    @classmethod
    def _describe(cls, prediction: Prediction) -> str:
        matchup = prediction.matchup
        site = "neutral site" if matchup.neutral_site else "home field"
        home, away = prediction.home_team, prediction.away_team
        winner = f"{prediction.winner.name} ({prediction.win_probability:.1%})"
        heading = "Average per game before kickoff"
        lines = [
            f"{away.name} at {home.name}, {matchup.game_date} ({site})",
            f"Predicted winner: {winner}",
            "",
            "Starting quarterback, rated in expected points added per play",
            cls._starter(home.team_id, prediction.home_qb),
            cls._starter(away.team_id, prediction.away_qb),
            "",
            f"{heading:<32}{home.team_id:>9}{away.team_id:>9}",
        ]
        lines += [
            f"{cls._label(stat.stat):<32}"
            f"{cls._number(stat.home):>9}{cls._number(stat.away):>9}"
            for stat in prediction.comparisons
        ]
        return "\n".join(lines)

    @staticmethod
    def _starter(team_id: str, starter: QbSummary) -> str:
        note = "  (assumed: previous starter)" if starter.assumed else ""
        name = starter.name or "unknown"
        return f"{team_id:<5}{name:<27}{starter.rating:>+9.3f}{note}"

    @staticmethod
    def _label(stat: str) -> str:
        own = stat.removesuffix(AGAINST_SUFFIX)
        label = own.replace("_", " ").replace("epa", "EPA")
        return label if own == stat else f"opponents' {label}"

    @staticmethod
    def _number(value: float | None) -> str:
        return MISSING if value is None else f"{value:.2f}"


class EvaluateCommand(Command):
    """Tests predictions on past seasons."""

    name = "evaluate"
    summary = "measure predictions against past seasons"

    def configure(self, parser: argparse.ArgumentParser) -> None:
        """Add the season range."""
        parser.add_argument(
            "--seasons",
            type=parse_seasons,
            required=True,
            help="seasons to test on, such as 2023-2025",
        )

    def execute(self, options: argparse.Namespace) -> None:
        """Evaluate the seasons and print the scores."""
        with self.open_database(options) as database:
            evaluation = EvaluationService(database).evaluate(
                options.seasons[0], options.seasons[-1]
            )
        print(self._describe(evaluation))

    @classmethod
    def _describe(cls, evaluation: Evaluation) -> str:
        seasons = f"Seasons {evaluation.first_season}-{evaluation.last_season}"
        excluded = (
            f"ties excluded: {evaluation.ties_excluded}, "
            f"without enough data: {evaluation.not_predicted}"
        )
        lines = [
            f"{seasons}: {evaluation.games} games ({excluded})",
            f"{'':<24}{'accuracy':>10}{'Brier score':>13}",
            cls._row("Logistic regression", evaluation.model),
            cls._row("Always the home team", evaluation.baseline),
        ]
        return "\n".join(lines)

    @staticmethod
    def _row(label: str, score: Score) -> str:
        return f"{label:<24}{score.accuracy:>10.1%}{score.brier_score:>13.4f}"


COMMANDS: Final[tuple[Command, ...]] = (
    IngestCommand(),
    PredictCommand(),
    EvaluateCommand(),
)


def add_data_dir_option(parser: argparse.ArgumentParser) -> None:
    """Add the option that every command shares."""
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="where downloads and the database are kept (default: data)",
    )
