"""Interchangeable ways to say when a game is played (Strategy)."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import ClassVar

from football_stats_compare.errors import MissingDataError
from football_stats_compare.models import Game


class GameTime(ABC):
    """When a game is played."""

    season: int

    @abstractmethod
    def includes(self, game: Game) -> bool:
        """Whether a scheduled game is played at this time."""

    @abstractmethod
    def first_date(self, scheduled: Sequence[Game]) -> date:
        """The earliest date, given the games scheduled at this time."""


@dataclass(frozen=True)
class GameWeek(GameTime):
    """A week of a season."""

    season: int
    week: int

    def includes(self, game: Game) -> bool:
        """Match the season and week."""
        return (game.season, game.week) == (self.season, self.week)

    def first_date(self, scheduled: Sequence[Game]) -> date:
        """Use the first game of the week."""
        if not scheduled:
            raise MissingDataError(
                f"no games loaded for season {self.season} week {self.week}; "
                "ingest that season, or use a date"
            )
        return min(game.game_date for game in scheduled)


@dataclass(frozen=True)
class GameDay(GameTime):
    """A calendar date."""

    # Games in January and February belong to the season of the year before.
    SEASON_START_MONTH: ClassVar[int] = 3

    day: date

    @property
    def season(self) -> int:
        """The season being played on this date."""
        return self.day.year - (self.day.month < self.SEASON_START_MONTH)

    def includes(self, game: Game) -> bool:
        """Match the date."""
        return game.game_date == self.day

    def first_date(self, scheduled: Sequence[Game]) -> date:
        """Use the date itself."""
        return self.day
