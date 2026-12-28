"""Mocked tests for every public service function."""

from dataclasses import replace
from datetime import date
from unittest.mock import Mock, create_autospec

import pytest

from football_stats_compare.compare.matchups import MatchupComparer
from football_stats_compare.compare.schedule import GameDay, GameWeek
from football_stats_compare.compare.strategies import (
    HomeTeamStrategy,
    PredictionStrategy,
)
from football_stats_compare.constants import TEAM_ALIASES
from football_stats_compare.errors import (
    InvalidMatchupError,
    MissingDataError,
    SourceError,
    UnknownPlayerError,
    UnknownTeamError,
)
from football_stats_compare.ingest.source import NflverseSource
from football_stats_compare.models import QbData, QbGame
from football_stats_compare.services.evaluate import EvaluationService
from football_stats_compare.services.ingest import IngestService
from football_stats_compare.services.predict import PredictionService
from football_stats_compare.services.training import load_comparer, training_examples
from football_stats_compare.storage.database import Database

from .builders import (
    QUARTERBACKS,
    TEAMS,
    make_game,
    make_league,
    make_stats,
    make_team_game,
)

WEEK_5 = GameWeek(2024, 5)


@pytest.fixture
def database() -> Mock:
    mock = create_autospec(Database, instance=True)
    games, team_games, qb_games = make_league(range(2021, 2025))
    mock.teams.return_value = TEAMS
    mock.aliases.return_value = TEAM_ALIASES
    mock.games.return_value = games
    mock.team_games.return_value = team_games
    mock.quarterbacks.return_value = QUARTERBACKS
    mock.qb_games.return_value = qb_games
    return mock


@pytest.fixture
def source() -> Mock:
    mock = create_autospec(NflverseSource, instance=True)
    mock.teams.return_value = TEAMS
    mock.games.side_effect = lambda season: [make_game(season)]
    mock.team_stats.side_effect = lambda season: [
        make_stats(f"{season}_01_BUF_KC", team) for team in ("KC", "BUF", None)
    ]
    mock.quarterbacks.side_effect = lambda season: QbData(
        QUARTERBACKS, [QbGame(f"{season}_01_BUF_KC", "allen", 40, 2.0)]
    )
    return mock


def test_ingest_checks_and_stores_each_season(source: Mock) -> None:
    database = create_autospec(Database, instance=True)

    reports = list(IngestService(source, database).ingest(range(2023, 2025)))

    source.refresh.assert_called_once_with()
    database.save_teams.assert_called_once_with(TEAMS, TEAM_ALIASES)
    saved = [call.args[0] for call in database.save_season.call_args_list]
    assert [(batch.season, len(batch.stats)) for batch in saved] == [
        (2023, 2),
        (2024, 2),
    ]
    assert [len(batch.qb_games) for batch in saved] == [1, 1]
    assert [(item.season, item.games, item.stat_rows) for item in reports] == [
        (2023, 1, 2),
        (2024, 1, 2),
    ]
    assert len(reports[0].issues) == 1


def test_ingest_rejects_a_season_without_games(source: Mock) -> None:
    database = create_autospec(Database, instance=True)
    source.games.side_effect = lambda season: []

    reports = IngestService(source, database).ingest([2030])

    with pytest.raises(SourceError, match="no games for season 2030"):
        next(reports)

    database.save_season.assert_not_called()


def test_training_uses_only_earlier_seasons_and_skips_the_first() -> None:
    games, team_games, qb_games = make_league(range(2021, 2025), weeks=2)
    comparer = MatchupComparer.from_records(games, team_games, qb_games)
    tie = make_game(2022, 3, score=(20, 20))
    unplayed = make_game(2022, 4, score=(None, None))

    examples = training_examples([*games, tie, unplayed], comparer, 2024)

    # Two games each from 2022 and 2023
    assert len(examples) == 4


def test_training_skips_games_without_complete_history() -> None:
    games = [make_game(2021), make_game(2022), make_game(2023)]
    team_games = [
        make_team_game("KC", 2022, games[1].game_date, None),
        make_team_game("BUF", 2022, games[1].game_date, 1.0),
    ]
    comparer = MatchupComparer.from_records(games, team_games, [])

    assert training_examples(games, comparer, 2024) == []


def test_predict_uses_the_schedule(database: Mock) -> None:
    games = database.games.return_value
    index = next(i for i, g in enumerate(games) if (g.season, g.week) == (2024, 5))
    games[index] = replace(games[index], home_rest=10, neutral_site=True)

    prediction = PredictionService(database).predict("BUF", "KC", WEEK_5)

    assert prediction.winner.team_id == "KC"
    assert 0.5 <= prediction.win_probability < 1
    assert prediction.matchup.rest_difference == 3
    assert prediction.matchup.neutral_site


def test_predict_ignores_the_result_and_later_games(database: Mock) -> None:
    before = PredictionService(database).predict("BUF", "KC", WEEK_5)
    cutoff = before.matchup.game_date
    database.team_games.return_value = [
        replace(game, stats=tuple(-value for value in game.stats))
        if game.game_date >= cutoff
        else game
        for game in database.team_games.return_value
    ]
    database.games.return_value = [
        replace(game, home_score=99, away_score=0) if game.game_date >= cutoff else game
        for game in database.games.return_value
    ]

    database.qb_games.return_value = [
        replace(row, epa=-99.0) if row.game_id >= "2024_05" else row
        for row in database.qb_games.return_value
    ]

    after = PredictionService(database).predict("BUF", "KC", WEEK_5)

    assert after == before


def test_predict_a_game_that_is_not_scheduled(database: Mock) -> None:
    service = PredictionService(database)

    by_week = service.predict("KC", "BUF", WEEK_5, neutral_site=True)
    by_date = service.predict("Kansas City Chiefs", "buf", GameDay(date(2025, 1, 26)))

    assert by_week.matchup.neutral_site
    assert by_week.matchup.game_date == date(2024, 10, 5)
    assert by_date.matchup.season == 2024
    assert by_date.matchup.rest_difference == 0


def test_neutral_site_can_override_the_schedule(database: Mock) -> None:
    prediction = PredictionService(database).predict("BUF", "KC", WEEK_5, True)

    assert prediction.matchup.neutral_site


def test_predict_shows_missing_stats_as_missing(database: Mock) -> None:
    database.team_games.return_value = [
        replace(game, stats=(None, *game.stats[1:]))
        if (game.team_id, game.season) == ("KC", 2024)
        or (game.team_id, game.season) == ("KC", 2023)
        else game
        for game in database.team_games.return_value
    ]

    prediction = PredictionService(database).predict("BUF", "KC", WEEK_5)

    assert prediction.comparisons[0].away is None
    assert prediction.comparisons[0].home is not None


def test_predict_accepts_another_strategy(database: Mock) -> None:
    service = PredictionService(database, HomeTeamStrategy)

    assert service.predict("BUF", "KC", WEEK_5).winner.team_id == "BUF"


def test_away_win_probability_is_the_complement(database: Mock) -> None:
    strategy = create_autospec(PredictionStrategy, instance=True)
    strategy.home_win_probability.return_value = 0.25

    prediction = PredictionService(database, lambda: strategy).predict(
        "KC", "BUF", WEEK_5
    )

    assert (prediction.winner.team_id, prediction.win_probability) == ("BUF", 0.75)


@pytest.mark.parametrize(
    ("home", "away", "when", "error", "message"),
    [
        ("XYZ", "KC", WEEK_5, UnknownTeamError, "unknown team 'XYZ'; use one of: BUF"),
        ("LV", "OAK", WEEK_5, InvalidMatchupError, "are the same"),
        ("LV", "KC", WEEK_5, MissingDataError, "no earlier games"),
        ("BUF", "KC", GameWeek(2024, 30), MissingDataError, "no games loaded"),
    ],
)
def test_predict_explains_what_is_wrong(
    database: Mock,
    home: str,
    away: str,
    when: GameWeek,
    error: type[Exception],
    message: str,
) -> None:
    service = PredictionService(database)

    with pytest.raises(error, match=message):
        service.predict(home, away, when)


def test_predict_needs_loaded_data(database: Mock) -> None:
    database.teams.return_value = []
    service = PredictionService(database)

    with pytest.raises(MissingDataError, match="run ingest first"):
        service.predict("BUF", "KC", WEEK_5)


def test_evaluate_scores_the_model_and_the_baseline(database: Mock) -> None:
    database.games.return_value += [
        make_game(2024, 7, score=(20, 20)),
        make_game(2024, 8, home="LV"),
        make_game(2024, 9, score=(None, None)),
    ]

    result = EvaluationService(database).evaluate(2023, 2024)

    assert (result.games, result.ties_excluded, result.not_predicted) == (12, 1, 1)
    # The home team wins weeks 2, 3 and 4 of 6 in both seasons
    assert result.baseline.accuracy == 0.5
    assert result.model.accuracy > result.baseline.accuracy


def test_evaluate_learns_only_from_earlier_seasons(database: Mock) -> None:
    strategy = create_autospec(PredictionStrategy, instance=True)
    strategy.home_win_probability.return_value = 0.5

    EvaluationService(database, lambda: strategy).evaluate(2023, 2024)

    # 2021 only supplies history, so just the six games of 2022 remain
    assert len(strategy.fit.call_args.args[0]) == 6


def test_evaluate_needs_every_season(database: Mock) -> None:
    service = EvaluationService(database)

    with pytest.raises(MissingDataError, match="2025, 2026"):
        service.evaluate(2024, 2026)


def test_predict_names_the_scheduled_starters(database: Mock) -> None:
    prediction = PredictionService(database).predict("BUF", "KC", WEEK_5)

    assert (prediction.home_qb.name, prediction.home_qb.assumed) == (
        "Josh Allen",
        False,
    )
    assert prediction.away_qb.name == "Pat Mahomes"
    assert prediction.away_qb.rating > prediction.home_qb.rating


def test_predict_assumes_the_previous_starter(database: Mock) -> None:
    prediction = PredictionService(database).predict(
        "KC", "BUF", GameDay(date(2025, 1, 26))
    )

    assert (prediction.home_qb.name, prediction.home_qb.assumed) == (
        "Pat Mahomes",
        True,
    )


def test_quarterback_rating_moves_with_him_to_another_team(database: Mock) -> None:
    service = PredictionService(database)

    swapped = service.predict(
        "BUF", "KC", WEEK_5, home_qb="pat mahomes", away_qb="Josh Allen"
    )

    usual = service.predict("BUF", "KC", WEEK_5)
    assert swapped.home_qb == usual.away_qb
    assert swapped.away_qb == usual.home_qb
    assert swapped.comparisons == usual.comparisons


def test_predict_rejects_an_unknown_quarterback(database: Mock) -> None:
    service = PredictionService(database)

    with pytest.raises(UnknownPlayerError, match="0 quarterbacks are named 'Nobody'"):
        service.predict("BUF", "KC", WEEK_5, home_qb="Nobody")


def test_seasons_stored_without_quarterbacks_must_be_loaded_again(
    database: Mock,
) -> None:
    database.qb_games.return_value = [
        row for row in database.qb_games.return_value if row.game_id > "2023"
    ]
    games = database.games()

    with pytest.raises(MissingDataError, match="2021 to 2022; ingest them again"):
        load_comparer(database, games)
