"""Tests for the ingest checks."""

from football_stats_compare.ingest.checks import build_checks
from football_stats_compare.models import Game, QbGame, SeasonBatch, TeamGameStats

from .builders import QUARTERBACKS, make_game, make_stats

TEAM_IDS = ["BUF", "KC", "LV"]
GAME_ID = "2024_01_BUF_KC"


def run_checks(
    games: list[Game], stats: list[TeamGameStats]
) -> tuple[SeasonBatch, list[str]]:
    batch = SeasonBatch(2024, games, stats)
    build_checks(TEAM_IDS).handle(batch)
    return batch, [issue.message for issue in batch.issues]


def test_clean_data_passes_unchanged() -> None:
    games, stats = [make_game()], [make_stats(), make_stats(team="BUF")]

    batch, messages = run_checks(games, stats)

    assert (batch.games, batch.stats, messages) == (games, stats, [])


def test_historical_abbreviations_join_to_current_ones() -> None:
    game = make_game(home="OAK", game_id="2003_01_KC_OAK", away="KC")
    stats = [make_stats(game.game_id, "LV"), make_stats(game.game_id, "KC")]

    batch, messages = run_checks([game], stats)

    assert batch.games[0].home_team_id == "LV"
    assert len(batch.stats) == 2
    assert messages == []


def test_blank_team_is_skipped_and_reported() -> None:
    stats = [make_stats(), make_stats(team="BUF"), make_stats(team=None)]

    batch, messages = run_checks([make_game()], stats)

    assert len(batch.stats) == 2
    assert messages == ["stat row has no team; skipped"]


def test_unknown_teams_are_skipped_and_reported() -> None:
    games = [make_game(), make_game(home="XXX", game_id="odd")]
    stats = [make_stats(), make_stats(team="BUF"), make_stats(team="YYY")]

    batch, messages = run_checks(games, stats)

    assert [game.game_id for game in batch.games] == [GAME_ID]
    assert messages == [
        "game has unknown team XXX; skipped",
        "stat row has unknown team YYY; skipped",
    ]


def test_rows_without_a_game_and_duplicates_are_reported() -> None:
    stats = [
        make_stats(),
        make_stats(team="BUF"),
        make_stats(),
        make_stats(team="LV"),
        make_stats("no_such_game"),
    ]

    batch, messages = run_checks([make_game()], stats)

    assert len(batch.stats) == 2
    assert messages == [
        "stat row for LV has no game; skipped",
        "stat row for KC has no game; skipped",
        "duplicate stat row for KC; skipped",
    ]


def test_completed_game_without_stats_is_reported() -> None:
    games = [make_game(), make_game(week=2, score=(None, None))]

    _, messages = run_checks(games, [make_stats()])

    assert messages == ["stats are missing for 1 team(s)"]


def test_single_missing_value_is_reported_and_stays_missing() -> None:
    stats = [make_stats(), make_stats(team="BUF", values=(None, 1.0, 2, 3, 40))]

    batch, messages = run_checks([make_game()], stats)

    assert batch.stats[1].values[0] is None
    assert messages == ["passing_epa is missing for BUF"]


def season_of_stats(
    zero_rows: int, rows: int = 40
) -> tuple[list[Game], list[TeamGameStats]]:
    games = [make_game(week=week) for week in range(1, rows // 2 + 1)]
    keys = [(game.game_id, team) for game in games for team in ("KC", "BUF")]
    stats = [
        make_stats(game_id, team, (1.0, 1.0, 2, 3, 0 if index < zero_rows else 40))
        for index, (game_id, team) in enumerate(keys)
    ]
    return games, stats


def test_season_of_zeros_is_loaded_as_missing() -> None:
    batch, messages = run_checks(*season_of_stats(zero_rows=39))

    assert {row.values[-1] for row in batch.stats} == {None}
    assert messages == ["penalty_yards was not recorded; loaded as missing"]


def test_ordinary_zeros_are_kept() -> None:
    batch, messages = run_checks(*season_of_stats(zero_rows=20))

    assert sum(row.values[-1] == 0 for row in batch.stats) == 20
    assert messages == []


def check_quarterbacks(game: Game, qb_games: list[QbGame]) -> tuple[Game, list[str]]:
    stats = [make_stats(), make_stats(team="BUF")]
    batch = SeasonBatch(2024, [game], stats, QUARTERBACKS, qb_games)
    build_checks(TEAM_IDS).handle(batch)
    return batch.games[0], [issue.message for issue in batch.issues]


def test_listed_starter_without_plays_is_ignored() -> None:
    game = make_game(qbs=("mahomes", "allen"))

    checked, messages = check_quarterbacks(game, [QbGame(GAME_ID, "mahomes", 30, 5.0)])

    assert (checked.home_qb_id, checked.away_qb_id) == ("mahomes", None)
    assert messages == ["listed starter Josh Allen did not play"]


def test_starters_are_kept_when_a_game_has_no_player_rows_or_is_unplayed() -> None:
    unplayed = make_game(qbs=("mahomes", "allen"), score=(None, None))
    without_rows = make_game(qbs=("mahomes", "allen"))

    assert check_quarterbacks(without_rows, []) == (without_rows, [])
    assert check_quarterbacks(unplayed, [QbGame(GAME_ID, "other", 1, 0.0)]) == (
        unplayed,
        [],
    )


def test_quarterback_rows_without_a_game_are_reported() -> None:
    _, messages = check_quarterbacks(make_game(), [QbGame("no_game", "allen", 9, 1.0)])

    assert messages == ["quarterback row allen has no game; skipped"]
