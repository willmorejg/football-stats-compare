"""Rates starting quarterbacks on their own results, whichever team they play for."""

from bisect import bisect_left
from collections import defaultdict
from collections.abc import Iterable
from datetime import date
from typing import Final

from football_stats_compare.models import Game, QbGame, Starter


class QuarterbackHistory:
    """Every quarterback's games and every team's starters, looked back on by date."""

    # Only the most recent plays count, about three seasons for a starter.
    RECENT_PLAYS: Final = 2000
    # An unproven quarterback is rated below average. The rating moves towards
    # his own results as he plays: at this many plays, both count equally.
    UNPROVEN_RATING: Final = -0.15
    UNPROVEN_PLAYS: Final = 100

    def __init__(
        self,
        games: Iterable[Game],
        qb_games: Iterable[QbGame],
        recent_plays: int = RECENT_PLAYS,
        unproven_rating: float = UNPROVEN_RATING,
        unproven_plays: int = UNPROVEN_PLAYS,
    ) -> None:
        self._recent_plays = recent_plays
        self._unproven_rating = unproven_rating
        self._unproven_plays = unproven_plays
        completed = sorted(
            (game for game in games if game.is_completed),
            key=lambda game: game.game_date,
        )
        dates = {game.game_id: game.game_date for game in completed}
        self._starters: dict[str, list[tuple[date, int, str]]] = defaultdict(list)
        for game in completed:
            for team_id, qb_id in (
                (game.home_team_id, game.home_qb_id),
                (game.away_team_id, game.away_qb_id),
            ):
                if qb_id is not None:
                    self._starters[team_id].append((game.game_date, game.season, qb_id))
        self._games: dict[str, list[tuple[date, int, float]]] = defaultdict(list)
        for row in qb_games:
            if row.epa is not None and row.game_id in dates:
                self._games[row.player_id].append(
                    (dates[row.game_id], row.plays, row.epa)
                )
        for rows in self._games.values():
            rows.sort()

    def starter(
        self, qb_id: str | None, team_id: str, season: int, before: date
    ) -> Starter:
        """Rate a team's starter. Without a name, assume its previous starter."""
        known_id = qb_id or self._previous_starter(team_id, season, before)
        return Starter(
            player_id=known_id,
            rating=self.rating(known_id, before),
            assumed=qb_id is None,
        )

    def rating(self, player_id: str | None, before: date) -> float:
        """Estimate expected points added per play, using only games before a date."""
        rows = self._games.get(player_id, [])
        plays, epa = 0, 0.0
        for _, game_plays, game_epa in reversed(rows[: bisect_left(rows, (before,))]):
            if plays >= self._recent_plays:
                break
            plays += game_plays
            epa += game_epa
        prior = self._unproven_rating * self._unproven_plays
        return (epa + prior) / (plays + self._unproven_plays)

    def _previous_starter(self, team_id: str, season: int, before: date) -> str | None:
        rows = self._starters.get(team_id, [])
        earlier = rows[: bisect_left(rows, (before,))]
        if not earlier or earlier[-1][1] < season - 1:
            return None
        return earlier[-1][2]
