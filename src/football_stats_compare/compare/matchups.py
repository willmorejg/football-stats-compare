"""Compares two teams and their starting quarterbacks before a game."""

from collections.abc import Iterable
from dataclasses import dataclass

from football_stats_compare.compare.features import (
    Features,
    TeamHistory,
    build_features,
)
from football_stats_compare.compare.quarterbacks import QuarterbackHistory
from football_stats_compare.models import (
    Game,
    Matchup,
    QbGame,
    Starter,
    StatComparison,
    TeamGame,
)


@dataclass(frozen=True)
class MatchupComparison:
    """What is known about both teams before a game."""

    stats: tuple[StatComparison, ...]
    home_starter: Starter
    away_starter: Starter
    features: Features


class MatchupComparer:
    """Combines the team and quarterback histories."""

    def __init__(self, teams: TeamHistory, quarterbacks: QuarterbackHistory) -> None:
        self._teams = teams
        self._quarterbacks = quarterbacks

    @classmethod
    def from_records(
        cls,
        games: Iterable[Game],
        team_games: Iterable[TeamGame],
        qb_games: Iterable[QbGame],
    ) -> MatchupComparer:
        """Build both histories."""
        return cls(TeamHistory(team_games), QuarterbackHistory(games, qb_games))

    def compare(self, matchup: Matchup) -> MatchupComparison | None:
        """Compare both sides, or return None if a team has no earlier games."""
        stats = self._teams.compare(matchup)
        if stats is None:
            return None
        home, away = (
            self._quarterbacks.starter(
                qb_id, team_id, matchup.season, matchup.game_date
            )
            for qb_id, team_id in (
                (matchup.home_qb_id, matchup.home_team_id),
                (matchup.away_qb_id, matchup.away_team_id),
            )
        )
        features = build_features(matchup, stats, home.rating - away.rating)
        return MatchupComparison(stats, home, away, features)
