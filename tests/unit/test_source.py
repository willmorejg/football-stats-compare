"""Tests for the nflverse source, using saved files instead of the network."""

import shutil
import urllib.error
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import BinaryIO
from unittest.mock import Mock, patch

import pytest

from football_stats_compare.errors import SourceError
from football_stats_compare.ingest.source import NflverseSource

FIXTURES = Path(__file__).parents[1] / "fixtures"


def open_fixture(url: str, timeout: int) -> BinaryIO:
    return (FIXTURES / url.rsplit("/", 1)[-1]).open("rb")


@pytest.fixture
def urlopen() -> Iterator[Mock]:
    with patch("urllib.request.urlopen", side_effect=open_fixture) as mock:
        yield mock


def test_reads_teams_without_old_abbreviations(tmp_path: Path, urlopen: Mock) -> None:
    source = NflverseSource(tmp_path / "raw")
    source.refresh()

    teams = {team.team_id: team.name for team in source.teams()}

    assert len(teams) == 32
    assert teams["LV"] == "Las Vegas Raiders"
    assert "OAK" not in teams


def test_reads_games(tmp_path: Path, urlopen: Mock) -> None:
    source = NflverseSource(tmp_path)
    source.refresh()

    games = {game.game_id: game for game in source.games(1999)}

    game = games["1999_01_ARI_PHI"]
    assert game.home_qb_id is not None
    assert game.game_date == date(1999, 9, 12)
    assert (game.home_team_id, game.away_team_id) == ("PHI", "ARI")
    assert (game.home_score, game.away_score) == (24, 25)
    assert not game.neutral_site
    assert source.games(2000) == []


def test_reads_team_stats(tmp_path: Path, urlopen: Mock) -> None:
    rows = NflverseSource(tmp_path).team_stats(1999)

    row = next(
        row for row in rows if (row.game_id, row.team_id) == ("1999_09_PHI_CAR", "PHI")
    )
    passing_epa, rushing_epa, turnovers, sacks, penalty_yards = row.values
    assert passing_epa == pytest.approx(-13.825, abs=0.001)
    assert rushing_epa == pytest.approx(6.541, abs=0.001)
    assert (turnovers, sacks, penalty_yards) == (5, 3, 88)


@pytest.mark.parametrize(
    "failure",
    [urllib.error.URLError("offline"), TimeoutError(), ConnectionResetError()],
)
def test_download_failure_keeps_the_previous_file(
    tmp_path: Path, failure: Exception
) -> None:
    previous = tmp_path / "stats_team_week_1999.parquet"
    shutil.copy(FIXTURES / previous.name, previous)
    source = NflverseSource(tmp_path)

    with (
        patch("urllib.request.urlopen", side_effect=failure),
        pytest.raises(SourceError, match="could not download"),
    ):
        source.team_stats(1999)

    assert previous.read_bytes() == (FIXTURES / previous.name).read_bytes()
    assert list(tmp_path.iterdir()) == [previous]


def test_unreadable_file_is_reported(tmp_path: Path) -> None:
    (tmp_path / "games.parquet").write_text("not parquet")
    source = NflverseSource(tmp_path)

    with pytest.raises(SourceError, match="could not read"):
        source.games(1999)


def test_reads_quarterbacks_and_their_plays(tmp_path: Path, urlopen: Mock) -> None:
    source = NflverseSource(tmp_path)
    source.refresh()

    data = source.quarterbacks(1999)

    names = {qb.player_id: qb.name for qb in data.quarterbacks}
    game = next(g for g in source.games(1999) if g.game_id == "1999_01_ARI_PHI")
    starter = next(
        row
        for row in data.games
        if (row.game_id, row.player_id) == (game.game_id, game.home_qb_id)
    )
    assert names[starter.player_id] == "Doug Pederson"
    assert starter.plays > 0
    assert starter.epa is not None
    # Everyone listed is a quarterback; the fixture also has running backs
    assert {row.player_id for row in data.games} <= names.keys()
    assert all(row.plays > 0 for row in data.games)
