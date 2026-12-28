"""Tests for the database, using one in memory."""

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import duckdb
import pytest

from football_stats_compare.errors import StorageError
from football_stats_compare.models import QbGame, SeasonBatch
from football_stats_compare.storage.database import Database

from .builders import QUARTERBACKS, TEAMS, make_game, make_stats


@pytest.fixture
def database() -> Iterator[Database]:
    with Database(":memory:") as opened:
        yield opened


def batch() -> SeasonBatch:
    stats = [make_stats(), make_stats(team="BUF", values=(-4.0, None, 1, 2, 55))]
    return SeasonBatch(2024, [make_game()], stats)


def test_teams_and_aliases_are_stored_once(database: Database) -> None:
    for _ in range(2):
        database.save_teams(TEAMS, {"OAK": "LV"})

    assert database.teams() == TEAMS
    assert database.aliases() == {"OAK": "LV"}


def test_saving_a_season_twice_creates_no_duplicates(database: Database) -> None:
    for _ in range(2):
        database.save_season(batch())

    assert database.games() == [make_game()]
    assert len(database.team_games()) == 2


def test_team_games_pair_own_and_opponent_stats(database: Database) -> None:
    database.save_season(batch())

    buffalo, kansas_city = database.team_games()

    assert kansas_city.team_id == "KC"
    assert kansas_city.stats == (24, 5.0, 1.0, 2, 3, 40, 17, -4.0, None, 1, 2, 55)
    assert buffalo.stats == (17, -4.0, None, 1, 2, 55, 24, 5.0, 1.0, 2, 3, 40)


def test_team_games_keep_points_when_stats_are_missing(database: Database) -> None:
    unplayed = make_game(week=2, score=(None, None))
    database.save_season(SeasonBatch(2024, [make_game(), unplayed], []))

    rows = database.team_games()

    assert len(rows) == 2
    assert rows[1].stats == (24, *[None] * 5, 17, *[None] * 5)


def test_saving_again_updates_and_removes_only_that_season(database: Database) -> None:
    other = make_game(season=2023)
    database.save_season(SeasonBatch(2023, [other], []))
    database.save_season(SeasonBatch(2024, [make_game(), make_game(week=2)], []))

    corrected = make_game(score=(27, 17))
    database.save_season(SeasonBatch(2024, [corrected], []))

    assert database.games() == [other, corrected]


def test_failed_save_changes_nothing(database: Database) -> None:
    database.save_season(batch())
    broken = replace(make_game(week=2), game_type=None)

    with pytest.raises(duckdb.Error):
        database.save_season(SeasonBatch(2024, [broken], []))

    assert database.games() == [make_game()]
    assert len(database.team_games()) == 2


def test_unreadable_database_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "football.duckdb"
    path.write_text("this is not a database file")

    with pytest.raises(StorageError, match="could not open"):
        Database(path)


def test_quarterbacks_are_replaced_with_their_season(database: Database) -> None:
    game = make_game(qbs=("mahomes", "allen"))
    kept = QbGame(game.game_id, "allen", 40, None)
    for rows in ([kept, QbGame(game.game_id, "mahomes", 30, 5.0)], [kept]):
        database.save_season(SeasonBatch(2024, [game], [], QUARTERBACKS, rows))

    assert database.games() == [game]
    assert database.quarterbacks() == QUARTERBACKS
    assert database.qb_games() == [kept]


def test_database_from_before_quarterbacks_is_upgraded(tmp_path: Path) -> None:
    path = tmp_path / "football.duckdb"
    with Database(path) as database:
        database.save_season(batch())
    with duckdb.connect(str(path)) as connection:
        connection.execute("ALTER TABLE games DROP COLUMN home_qb_id")
        connection.execute("ALTER TABLE games DROP COLUMN away_qb_id")
        connection.execute("DROP TABLE qb_games")

    with Database(path) as database:
        assert database.games() == [make_game()]
        assert database.qb_games() == []
