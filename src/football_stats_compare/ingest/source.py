"""Downloads nflverse files and reads them."""

import shutil
import urllib.request
from http.client import HTTPException
from pathlib import Path
from typing import Final

import duckdb

from football_stats_compare.constants import TEAM_ALIASES
from football_stats_compare.errors import SourceError
from football_stats_compare.models import (
    Game,
    QbData,
    QbGame,
    Quarterback,
    Team,
    TeamGameStats,
)


class NflverseSource:
    """Reads teams, games, team stats and quarterbacks from nflverse."""

    BASE_URL: Final = "https://github.com/nflverse/nflverse-data/releases/download"
    TEAMS_FILE: Final = "teams/teams_colors_logos.parquet"
    GAMES_FILE: Final = "schedules/games.parquet"
    STATS_FILE: Final = "stats_team/stats_team_week_{season}.parquet"
    PLAYERS_FILE: Final = "stats_player/stats_player_week_{season}.parquet"
    TIMEOUT_SECONDS: Final = 60
    NEUTRAL_LOCATION: Final = "Neutral"

    TEAMS_QUERY: Final = """
        SELECT team_abbr, team_name FROM read_parquet(?) ORDER BY team_abbr
    """
    GAMES_QUERY: Final = """
        SELECT game_id, season, game_type, week, CAST(gameday AS DATE),
               home_team, away_team, home_score, away_score,
               location = ?, home_rest, away_rest, home_qb_id, away_qb_id
        FROM read_parquet(?)
        WHERE season = ?
        ORDER BY gameday, game_id
    """
    # Same order as STORED_STATS
    STATS_QUERY: Final = """
        SELECT game_id, team, passing_epa, rushing_epa,
               passing_interceptions + fumbles_lost_total,
               sacks_suffered, penalty_yards
        FROM read_parquet(?)
        ORDER BY game_id, team
    """

    # Starters who play another position are included.
    STARTERS_QUERY: Final = """
        WITH starters AS (
            SELECT home_qb_id AS player_id, home_qb_name AS name
            FROM read_parquet($games) WHERE season = $season
            UNION ALL
            SELECT away_qb_id, away_qb_name
            FROM read_parquet($games) WHERE season = $season
        ), plays AS (
            SELECT game_id, player_id, player_display_name AS name,
                   attempts + sacks_suffered AS dropbacks, carries,
                   passing_epa, rushing_epa
            FROM read_parquet($players)
            WHERE position = 'QB'
               OR player_id IN (SELECT player_id FROM starters)
        )
    """
    # The schedule sometimes has the wrong name, so its names come second.
    QUARTERBACKS_QUERY: Final = f"""
        {STARTERS_QUERY}
        SELECT player_id, coalesce(any_value(plays.name), any_value(starters.name))
        FROM plays FULL JOIN starters USING (player_id)
        WHERE player_id IS NOT NULL
        GROUP BY player_id
        ORDER BY player_id
    """
    # No passes or no runs adds nothing. Plays without a value are missing.
    QB_GAMES_QUERY: Final = f"""
        {STARTERS_QUERY}
        SELECT game_id, player_id, dropbacks + carries,
               CASE WHEN dropbacks = 0 THEN 0 ELSE passing_epa END
               + CASE WHEN carries = 0 THEN 0 ELSE rushing_epa END
        FROM plays
        WHERE dropbacks + carries > 0
        ORDER BY game_id, player_id
    """

    def __init__(self, download_dir: Path) -> None:
        self._download_dir = download_dir

    def refresh(self) -> None:
        """Download the files that cover every season."""
        self._download(self.TEAMS_FILE)
        self._download(self.GAMES_FILE)

    def teams(self) -> list[Team]:
        """Read the current franchises."""
        rows = self._query(self.TEAMS_QUERY, [self._path(self.TEAMS_FILE)])
        return [Team(*row) for row in rows if row[0] not in TEAM_ALIASES]

    def games(self, season: int) -> list[Game]:
        """Read one season's schedule and results."""
        path = self._path(self.GAMES_FILE)
        rows = self._query(self.GAMES_QUERY, [self.NEUTRAL_LOCATION, path, season])
        return [Game(*row) for row in rows]

    def team_stats(self, season: int) -> list[TeamGameStats]:
        """Download and read one season's team stats."""
        file = self.STATS_FILE.format(season=season)
        self._download(file)
        rows = self._query(self.STATS_QUERY, [self._path(file)])
        return [
            TeamGameStats(game_id, team, tuple(values))
            for game_id, team, *values in rows
        ]

    def quarterbacks(self, season: int) -> QbData:
        """Download and read one season's quarterbacks and their games."""
        file = self.PLAYERS_FILE.format(season=season)
        self._download(file)
        parameters = {
            "games": self._path(self.GAMES_FILE),
            "players": self._path(file),
            "season": season,
        }
        names = self._query(self.QUARTERBACKS_QUERY, parameters)
        games = self._query(self.QB_GAMES_QUERY, parameters)
        return QbData(
            [Quarterback(*row) for row in names], [QbGame(*row) for row in games]
        )

    def _path(self, file: str) -> str:
        return str(self._download_dir / Path(file).name)

    def _download(self, file: str) -> None:
        url = f"{self.BASE_URL}/{file}"
        target = Path(self._path(file))
        partial = target.with_suffix(".partial")
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with (
                urllib.request.urlopen(url, timeout=self.TIMEOUT_SECONDS) as response,
                partial.open("wb") as output,
            ):
                shutil.copyfileobj(response, output)
        except (OSError, HTTPException) as error:
            partial.unlink(missing_ok=True)
            raise SourceError(f"could not download {url}: {error}") from error
        partial.replace(target)

    @staticmethod
    def _query(sql: str, parameters: list[object] | dict[str, object]) -> list[tuple]:
        try:
            with duckdb.connect() as connection:
                return connection.execute(sql, parameters).fetchall()
        except duckdb.Error as error:
            raise SourceError(f"could not read nflverse data: {error}") from error
