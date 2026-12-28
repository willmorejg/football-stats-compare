"""Loads seasons from the source into the database."""

from collections.abc import Iterable, Iterator
from typing import Protocol

from football_stats_compare.constants import TEAM_ALIASES
from football_stats_compare.errors import SourceError
from football_stats_compare.ingest.checks import build_checks
from football_stats_compare.models import (
    Game,
    QbData,
    SeasonBatch,
    SeasonReport,
    Team,
    TeamGameStats,
)
from football_stats_compare.storage.database import Database


class Source(Protocol):
    """What the service needs from a data source."""

    def refresh(self) -> None:
        """Fetch the data that covers every season."""

    def teams(self) -> list[Team]:
        """Read the franchises."""

    def games(self, season: int) -> list[Game]:
        """Read one season's games."""

    def team_stats(self, season: int) -> list[TeamGameStats]:
        """Read one season's team stats."""

    def quarterbacks(self, season: int) -> QbData:
        """Read one season's quarterbacks and their games."""


class IngestService:
    """Fetches, checks and stores games and team stats."""

    def __init__(self, source: Source, database: Database) -> None:
        self._source = source
        self._database = database

    def ingest(self, seasons: Iterable[int]) -> Iterator[SeasonReport]:
        """Load each season, reporting on it as soon as it is stored."""
        self._source.refresh()
        teams = self._source.teams()
        checks = build_checks([team.team_id for team in teams])
        self._database.save_teams(teams, TEAM_ALIASES)
        for season in seasons:
            games = self._source.games(season)
            if not games:
                raise SourceError(f"the source has no games for season {season}")
            stats = self._source.team_stats(season)
            qbs = self._source.quarterbacks(season)
            batch = SeasonBatch(season, games, stats, qbs.quarterbacks, qbs.games)
            checks.handle(batch)
            self._database.save_season(batch)
            yield SeasonReport(
                season, len(batch.games), len(batch.stats), tuple(batch.issues)
            )
