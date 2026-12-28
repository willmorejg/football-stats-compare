"""Checks applied to each season before it is stored.

Each check handles one kind of problem and passes the batch to the next one
(Chain of Responsibility).
"""

from abc import ABC, abstractmethod
from collections import Counter, defaultdict
from collections.abc import Collection
from dataclasses import replace
from functools import reduce
from typing import Final

from football_stats_compare.constants import STORED_STATS, TEAM_ALIASES
from football_stats_compare.models import Game, SeasonBatch, TeamGameStats


class IngestCheck(ABC):
    """One link in the chain."""

    def __init__(self, next_check: IngestCheck | None = None) -> None:
        self._next = next_check

    def handle(self, batch: SeasonBatch) -> None:
        """Apply this check, then the rest of the chain."""
        self.apply(batch)
        if self._next is not None:
            self._next.handle(batch)

    @abstractmethod
    def apply(self, batch: SeasonBatch) -> None:
        """Correct the batch in place and report problems."""


class BlankTeamCheck(IngestCheck):
    """Removes stat rows that do not name a team."""

    def apply(self, batch: SeasonBatch) -> None:
        """Drop and report rows with a blank team."""
        for row in batch.stats:
            if not row.team_id:
                batch.report(row.game_id, "stat row has no team; skipped")
        batch.stats = [row for row in batch.stats if row.team_id]


class TeamMappingCheck(IngestCheck):
    """Maps historical abbreviations to current ones."""

    def __init__(
        self, team_ids: Collection[str], next_check: IngestCheck | None = None
    ) -> None:
        super().__init__(next_check)
        self._team_ids = frozenset(team_ids)

    def apply(self, batch: SeasonBatch) -> None:
        """Map every team, dropping and reporting rows with unknown ones."""
        games = [
            replace(
                game,
                home_team_id=self._current(game.home_team_id),
                away_team_id=self._current(game.away_team_id),
            )
            for game in batch.games
        ]
        batch.games = [game for game in games if self._game_is_known(game, batch)]
        stats = [
            replace(row, team_id=self._current(row.team_id)) for row in batch.stats
        ]
        batch.stats = [row for row in stats if self._row_is_known(row, batch)]

    @staticmethod
    def _current(team_id: str | None) -> str | None:
        return TEAM_ALIASES.get(team_id, team_id)

    def _game_is_known(self, game: Game, batch: SeasonBatch) -> bool:
        unknown = {game.home_team_id, game.away_team_id} - self._team_ids
        if unknown:
            names = ", ".join(sorted(str(team) for team in unknown))
            batch.report(game.game_id, f"game has unknown team {names}; skipped")
        return not unknown

    def _row_is_known(self, row: TeamGameStats, batch: SeasonBatch) -> bool:
        known = row.team_id in self._team_ids
        if not known:
            batch.report(
                row.game_id, f"stat row has unknown team {row.team_id}; skipped"
            )
        return known


class UnmatchedRowCheck(IngestCheck):
    """Removes stat rows that do not belong to a game."""

    def apply(self, batch: SeasonBatch) -> None:
        """Drop and report rows that cannot be joined to a game."""
        expected = {
            (game.game_id, team_id)
            for game in batch.games
            for team_id in (game.home_team_id, game.away_team_id)
        }
        matched = []
        for row in batch.stats:
            if (row.game_id, row.team_id) in expected:
                matched.append(row)
            else:
                batch.report(
                    row.game_id, f"stat row for {row.team_id} has no game; skipped"
                )
        batch.stats = matched


class DuplicateRowCheck(IngestCheck):
    """Keeps the first stat row for each team and game."""

    def apply(self, batch: SeasonBatch) -> None:
        """Drop and report repeated rows."""
        unique: dict[tuple[str, str | None], TeamGameStats] = {}
        for row in batch.stats:
            if unique.setdefault((row.game_id, row.team_id), row) is not row:
                batch.report(
                    row.game_id, f"duplicate stat row for {row.team_id}; skipped"
                )
        batch.stats = list(unique.values())


class UnrecordedZeroCheck(IngestCheck):
    """Treats a stat as missing when nearly every row of a season is zero."""

    ZERO_SHARE: Final = 0.95
    MINIMUM_ROWS: Final = 32

    def apply(self, batch: SeasonBatch) -> None:
        """Replace zeros that mean "not recorded" with missing values."""
        if len(batch.stats) < self.MINIMUM_ROWS:
            return
        for index, stat in enumerate(STORED_STATS):
            zeros = sum(row.values[index] == 0 for row in batch.stats)
            if zeros / len(batch.stats) >= self.ZERO_SHARE:
                batch.report(
                    str(batch.season), f"{stat} was not recorded; loaded as missing"
                )
                batch.stats = [self._without(row, index) for row in batch.stats]

    @staticmethod
    def _without(row: TeamGameStats, index: int) -> TeamGameStats:
        values = (*row.values[:index], None, *row.values[index + 1 :])
        return TeamGameStats(row.game_id, row.team_id, values)


class MissingValueCheck(IngestCheck):
    """Reports single stats that are missing. They stay missing, not zero."""

    def apply(self, batch: SeasonBatch) -> None:
        """Report missing values, except stats missing for the whole season."""
        missing: dict[str, list[TeamGameStats]] = defaultdict(list)
        for row in batch.stats:
            for stat, value in zip(STORED_STATS, row.values, strict=True):
                if value is None:
                    missing[stat].append(row)
        for stat, rows in missing.items():
            if len(rows) < len(batch.stats):
                for row in rows:
                    batch.report(row.game_id, f"{stat} is missing for {row.team_id}")


class MissingRowCheck(IngestCheck):
    """Reports completed games without stats for both teams."""

    TEAMS_PER_GAME: Final = 2

    def apply(self, batch: SeasonBatch) -> None:
        """Report each completed game that lacks stat rows."""
        rows = Counter(row.game_id for row in batch.stats)
        for game in batch.games:
            absent = self.TEAMS_PER_GAME - rows[game.game_id]
            if game.is_completed and absent:
                batch.report(game.game_id, f"stats are missing for {absent} team(s)")


class UnmatchedQbCheck(IngestCheck):
    """Removes quarterback rows that do not belong to a game."""

    def apply(self, batch: SeasonBatch) -> None:
        """Drop and report rows that cannot be joined to a game."""
        game_ids = {game.game_id for game in batch.games}
        for row in batch.qb_games:
            if row.game_id not in game_ids:
                batch.report(
                    row.game_id, f"quarterback row {row.player_id} has no game; skipped"
                )
        batch.qb_games = [row for row in batch.qb_games if row.game_id in game_ids]


class StarterCheck(IngestCheck):
    """Ignores a listed starter who had no plays in a completed game."""

    def apply(self, batch: SeasonBatch) -> None:
        """Report wrong starters and leave them unknown."""
        played = {(row.game_id, row.player_id) for row in batch.qb_games}
        recorded = {row.game_id for row in batch.qb_games}
        names = {qb.player_id: qb.name for qb in batch.quarterbacks}

        def confirmed(game: Game, qb_id: str | None) -> str | None:
            if qb_id is None or (game.game_id, qb_id) in played:
                return qb_id
            batch.report(
                game.game_id, f"listed starter {names.get(qb_id, qb_id)} did not play"
            )
            return None

        batch.games = [
            replace(
                game,
                home_qb_id=confirmed(game, game.home_qb_id),
                away_qb_id=confirmed(game, game.away_qb_id),
            )
            if game.is_completed and game.game_id in recorded
            else game
            for game in batch.games
        ]


def build_checks(team_ids: Collection[str]) -> IngestCheck:
    """Link the checks in the order they must run."""
    links = (
        BlankTeamCheck,
        lambda next_check: TeamMappingCheck(team_ids, next_check),
        UnmatchedRowCheck,
        DuplicateRowCheck,
        UnrecordedZeroCheck,
        MissingValueCheck,
        UnmatchedQbCheck,
        StarterCheck,
    )
    return reduce(
        lambda next_check, link: link(next_check), reversed(links), MissingRowCheck()
    )
