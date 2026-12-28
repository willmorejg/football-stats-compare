"""The DuckDB database."""

from collections.abc import Iterable, Sequence
from datetime import date
from pathlib import Path
from types import TracebackType
from typing import Final, Self

import duckdb

from football_stats_compare.constants import (
    AGAINST_SUFFIX,
    POINTS,
    STORED_STATS,
)
from football_stats_compare.errors import StorageError
from football_stats_compare.models import (
    Game,
    QbGame,
    Quarterback,
    SeasonBatch,
    Team,
    TeamGame,
)


class Database:
    """Reads and writes the project's tables."""

    SCHEMA: Final = """
        CREATE TABLE IF NOT EXISTS teams (
            team_id VARCHAR PRIMARY KEY,
            name VARCHAR NOT NULL
        );
        CREATE TABLE IF NOT EXISTS team_aliases (
            alias VARCHAR PRIMARY KEY,
            team_id VARCHAR NOT NULL
        );
        CREATE TABLE IF NOT EXISTS games (
            game_id VARCHAR PRIMARY KEY,
            season INTEGER NOT NULL,
            game_type VARCHAR NOT NULL,
            week INTEGER NOT NULL,
            game_date DATE NOT NULL,
            home_team_id VARCHAR NOT NULL,
            away_team_id VARCHAR NOT NULL,
            home_score INTEGER,
            away_score INTEGER,
            neutral_site BOOLEAN NOT NULL,
            home_rest INTEGER,
            away_rest INTEGER,
            home_qb_id VARCHAR,
            away_qb_id VARCHAR
        );
        ALTER TABLE games ADD COLUMN IF NOT EXISTS home_qb_id VARCHAR;
        ALTER TABLE games ADD COLUMN IF NOT EXISTS away_qb_id VARCHAR;
        CREATE TABLE IF NOT EXISTS quarterbacks (
            player_id VARCHAR PRIMARY KEY,
            name VARCHAR
        );
        CREATE TABLE IF NOT EXISTS qb_games (
            game_id VARCHAR,
            player_id VARCHAR,
            plays INTEGER NOT NULL,
            epa DOUBLE,
            PRIMARY KEY (game_id, player_id)
        );
        CREATE TABLE IF NOT EXISTS team_game_stats (
            game_id VARCHAR,
            team_id VARCHAR,
            passing_epa DOUBLE,
            rushing_epa DOUBLE,
            turnovers INTEGER,
            sacks_suffered INTEGER,
            penalty_yards INTEGER,
            PRIMARY KEY (game_id, team_id)
        );
    """
    TEAM_TYPES: Final = ("VARCHAR", "VARCHAR")
    GAME_TYPES: Final = (
        *("VARCHAR", "INTEGER", "VARCHAR", "INTEGER", "DATE", "VARCHAR", "VARCHAR"),
        *("INTEGER", "INTEGER", "BOOLEAN", "INTEGER", "INTEGER"),
        *("VARCHAR", "VARCHAR"),
    )
    STATS_TYPES: Final = (
        *("VARCHAR", "VARCHAR", "DOUBLE", "DOUBLE"),
        *("INTEGER", "INTEGER", "INTEGER"),
    )
    QB_TYPES: Final = ("VARCHAR", "VARCHAR")
    QB_GAME_TYPES: Final = ("VARCHAR", "VARCHAR", "INTEGER", "DOUBLE")
    GAMES_QUERY: Final = "SELECT * FROM games ORDER BY game_date, game_id"

    def __init__(self, path: Path | str) -> None:
        if isinstance(path, Path):
            path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._connection = duckdb.connect(str(path))
        except duckdb.Error as error:
            raise StorageError(f"could not open the database: {error}") from error
        self._connection.execute(self.SCHEMA)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        error_type: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        """Close the connection."""
        self._connection.close()

    def save_teams(self, teams: Iterable[Team], aliases: dict[str, str]) -> None:
        """Add or update the franchises and their other abbreviations."""
        rows = [(team.team_id, team.name) for team in teams]
        self._upsert("teams", self.TEAM_TYPES, rows)
        self._upsert("team_aliases", self.TEAM_TYPES, list(aliases.items()))

    def save_season(self, batch: SeasonBatch) -> None:
        """Replace one season's games and stats, or change nothing on error."""
        games = [
            (
                *(game.game_id, game.season, game.game_type, game.week),
                *(game.game_date, game.home_team_id, game.away_team_id),
                *(game.home_score, game.away_score, game.neutral_site),
                *(game.home_rest, game.away_rest, game.home_qb_id, game.away_qb_id),
            )
            for game in batch.games
        ]
        stats = [(row.game_id, row.team_id, *row.values) for row in batch.stats]
        quarterbacks = [(qb.player_id, qb.name) for qb in batch.quarterbacks]
        qb_games = [
            (row.game_id, row.player_id, row.plays, row.epa) for row in batch.qb_games
        ]
        self._connection.begin()
        try:
            self._remove_stale(batch)
            self._upsert("games", self.GAME_TYPES, games)
            self._upsert("team_game_stats", self.STATS_TYPES, stats)
            self._upsert("quarterbacks", self.QB_TYPES, quarterbacks)
            self._upsert("qb_games", self.QB_GAME_TYPES, qb_games)
        except duckdb.Error:
            self._connection.rollback()
            raise
        self._connection.commit()

    def teams(self) -> list[Team]:
        """Read the franchises."""
        rows = self._connection.execute(
            "SELECT team_id, name FROM teams ORDER BY team_id"
        ).fetchall()
        return [Team(*row) for row in rows]

    def aliases(self) -> dict[str, str]:
        """Read the other abbreviations, mapped to current ones."""
        rows = self._connection.execute("SELECT alias, team_id FROM team_aliases")
        return dict(rows.fetchall())

    def games(self) -> list[Game]:
        """Read every game, oldest first."""
        return [
            Game(*row) for row in self._connection.execute(self.GAMES_QUERY).fetchall()
        ]

    def quarterbacks(self) -> list[Quarterback]:
        """Read every quarterback."""
        rows = self._connection.execute(
            "SELECT player_id, name FROM quarterbacks ORDER BY player_id"
        ).fetchall()
        return [Quarterback(*row) for row in rows]

    def qb_games(self) -> list[QbGame]:
        """Read every quarterback's games."""
        rows = self._connection.execute(
            "SELECT game_id, player_id, plays, epa FROM qb_games"
        ).fetchall()
        return [QbGame(*row) for row in rows]

    def team_games(self) -> list[TeamGame]:
        """Read each team's completed games, with its own and opponent's stats."""
        own = ", ".join(f"own.{stat}" for stat in STORED_STATS)
        against = ", ".join(
            f"opponent.{stat} AS {stat}{AGAINST_SUFFIX}" for stat in STORED_STATS
        )
        rows = self._connection.execute(f"""
            WITH sides AS (
                SELECT game_id, season, game_date, home_team_id AS team_id,
                       away_team_id AS opponent_id, home_score AS {POINTS},
                       away_score AS {POINTS}{AGAINST_SUFFIX}
                FROM games
                UNION ALL
                SELECT game_id, season, game_date, away_team_id, home_team_id,
                       away_score, home_score
                FROM games
            )
            SELECT sides.team_id, season, game_date,
                   {POINTS}, {own}, {POINTS}{AGAINST_SUFFIX}, {against}
            FROM sides
            LEFT JOIN team_game_stats AS own
                ON own.game_id = sides.game_id AND own.team_id = sides.team_id
            LEFT JOIN team_game_stats AS opponent
                ON opponent.game_id = sides.game_id
                AND opponent.team_id = sides.opponent_id
            WHERE {POINTS} IS NOT NULL AND {POINTS}{AGAINST_SUFFIX} IS NOT NULL
            ORDER BY game_date, sides.game_id, sides.team_id
        """).fetchall()
        return [
            TeamGame(team_id, season, game_date, tuple(stats))
            for team_id, season, game_date, *stats in rows
        ]

    def _remove_stale(self, batch: SeasonBatch) -> None:
        """Remove rows of this season that the source no longer has."""
        stat_keys = [f"{row.game_id}/{row.team_id}" for row in batch.stats]
        qb_keys = [f"{row.game_id}/{row.player_id}" for row in batch.qb_games]
        game_ids = [game.game_id for game in batch.games]
        self._connection.execute(
            """
            DELETE FROM qb_games
            WHERE game_id IN (SELECT game_id FROM games WHERE season = ?)
              AND NOT list_contains(?::VARCHAR[], game_id || '/' || player_id)
            """,
            [batch.season, qb_keys],
        )
        self._connection.execute(
            """
            DELETE FROM team_game_stats
            WHERE game_id IN (SELECT game_id FROM games WHERE season = ?)
              AND NOT list_contains(?::VARCHAR[], game_id || '/' || team_id)
            """,
            [batch.season, stat_keys],
        )
        self._connection.execute(
            """
            DELETE FROM games
            WHERE season = ? AND NOT list_contains(?::VARCHAR[], game_id)
            """,
            [batch.season, game_ids],
        )

    def _upsert(
        self,
        table: str,
        types: Sequence[str],
        rows: Sequence[tuple[str | float | date | None, ...]],
    ) -> None:
        """Insert rows, replacing those with the same key. Sends whole columns."""
        if not rows:
            return
        columns = [list(column) for column in zip(*rows, strict=True)]
        values = ", ".join(f"unnest(?::{sql_type}[])" for sql_type in types)
        self._connection.execute(
            f"INSERT OR REPLACE INTO {table} SELECT {values}", columns
        )
