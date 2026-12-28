"""Turns past games into the numbers a prediction method compares."""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final

from football_stats_compare.constants import COMPARED_STATS
from football_stats_compare.models import Matchup, StatComparison, TeamGame

type Averages = tuple[float | None, ...]


@dataclass(frozen=True)
class Features:
    """What a prediction method sees: home minus away, or None when missing."""

    stat_differences: tuple[float | None, ...]
    rest_difference: float
    home_advantage: float
    qb_difference: float

    @property
    def is_complete(self) -> bool:
        """Whether every stat is known for both teams."""
        return None not in self.stat_differences

    def as_vector(self) -> list[float]:
        """List the values. A missing difference favours neither team."""
        differences = [value or 0.0 for value in self.stat_differences]
        return [
            *differences,
            self.rest_difference,
            self.home_advantage,
            self.qb_difference,
        ]


class TeamHistory:
    """Every team's completed games, used to look back from a given date."""

    # Games into a season after which last season no longer counts.
    CARRY_OVER_GAMES: Final = 8

    def __init__(
        self,
        team_games: Iterable[TeamGame],
        carry_over_games: int = CARRY_OVER_GAMES,
    ) -> None:
        self._carry_over_games = carry_over_games
        self._games: dict[tuple[str, int], list[TeamGame]] = defaultdict(list)
        for game in team_games:
            self._games[game.team_id, game.season].append(game)

    def averages(self, team_id: str, season: int, before: date) -> Averages | None:
        """Average a team's stats per game, using only games before a date.

        Last season is blended in until the team has played enough games.
        Returns None when the team has no earlier games in either season.
        """
        current = self._before(team_id, season, before)
        previous = self._before(team_id, season - 1, before)
        if not current and not previous:
            return None
        weight = min(len(current) / self._carry_over_games, 1.0)
        return tuple(
            self._blend(now, then, weight)
            for now, then in zip(
                self._average(current), self._average(previous), strict=True
            )
        )

    def compare(self, matchup: Matchup) -> tuple[StatComparison, ...] | None:
        """Compare both teams' averages before a game, if both have any."""
        home, away = (
            self.averages(team_id, matchup.season, matchup.game_date)
            for team_id in (matchup.home_team_id, matchup.away_team_id)
        )
        if home is None or away is None:
            return None
        return tuple(
            StatComparison(*values)
            for values in zip(COMPARED_STATS, home, away, strict=True)
        )

    def _before(self, team_id: str, season: int, before: date) -> list[TeamGame]:
        games = self._games.get((team_id, season), [])
        return [game for game in games if game.game_date < before]

    @staticmethod
    def _average(games: Sequence[TeamGame]) -> Averages:
        averages = []
        for index in range(len(COMPARED_STATS)):
            known = [
                game.stats[index] for game in games if game.stats[index] is not None
            ]
            averages.append(sum(known) / len(known) if known else None)
        return tuple(averages)

    @staticmethod
    def _blend(now: float | None, then: float | None, weight: float) -> float | None:
        if now is None:
            return then
        if then is None:
            return now
        return weight * now + (1 - weight) * then


def build_features(
    matchup: Matchup, comparisons: Sequence[StatComparison], qb_difference: float
) -> Features:
    """Combine the stat comparison with rest, home advantage and quarterbacks."""
    return Features(
        stat_differences=tuple(
            None if stat.home is None or stat.away is None else stat.home - stat.away
            for stat in comparisons
        ),
        rest_difference=float(matchup.rest_difference),
        home_advantage=float(not matchup.neutral_site),
        qb_difference=qb_difference,
    )
