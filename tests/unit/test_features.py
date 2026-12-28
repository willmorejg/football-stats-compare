"""Tests for the team averages, with hand-checked numbers."""

from datetime import date

import pytest

from football_stats_compare.compare.features import TeamHistory, build_features
from football_stats_compare.constants import COMPARED_STATS
from football_stats_compare.models import Matchup, StatComparison

from .builders import make_team_game

LAST_YEAR = date(2023, 10, 1)
WEEK_1, WEEK_2, WEEK_3 = date(2024, 9, 8), date(2024, 9, 15), date(2024, 9, 22)


def first(averages: tuple[float | None, ...] | None) -> float | None:
    assert averages is not None
    assert len(set(averages)) == 1
    return averages[0]


def test_last_season_fades_out_as_games_are_played() -> None:
    history = TeamHistory(
        [
            make_team_game("KC", 2023, LAST_YEAR, 10.0),
            make_team_game("KC", 2023, date(2023, 10, 8), 20.0),
            make_team_game("KC", 2024, WEEK_1, 30.0),
            make_team_game("KC", 2024, WEEK_2, 40.0),
        ],
        carry_over_games=2,
    )

    # No games yet: last season only, (10 + 20) / 2
    assert first(history.averages("KC", 2024, WEEK_1)) == 15.0
    # One of two games: half of 30 plus half of 15
    assert first(history.averages("KC", 2024, WEEK_2)) == 22.5
    # Two of two games: this season only, (30 + 40) / 2
    assert first(history.averages("KC", 2024, WEEK_3)) == 35.0


def test_the_game_itself_and_later_games_are_never_used() -> None:
    known = [make_team_game("KC", 2024, WEEK_1, 30.0)]
    future = [
        make_team_game("KC", 2024, WEEK_2, 999.0),
        make_team_game("KC", 2024, WEEK_3, 999.0),
    ]

    with_future = TeamHistory(known + future).averages("KC", 2024, WEEK_2)

    assert with_future == TeamHistory(known).averages("KC", 2024, WEEK_2)
    assert first(with_future) == 30.0


def test_games_before_last_season_are_not_used() -> None:
    history = TeamHistory([make_team_game("KC", 2022, date(2022, 9, 11), 10.0)])

    assert history.averages("KC", 2024, WEEK_1) is None


def test_missing_values_are_left_out_of_the_average() -> None:
    history = TeamHistory(
        [
            make_team_game("KC", 2024, WEEK_1, None),
            make_team_game("KC", 2024, WEEK_2, 8.0),
            make_team_game("BUF", 2024, WEEK_1, None),
        ]
    )

    assert first(history.averages("KC", 2024, WEEK_3)) == 8.0
    assert first(history.averages("BUF", 2024, WEEK_3)) is None


def test_compare_needs_history_for_both_teams() -> None:
    history = TeamHistory([make_team_game("KC", 2024, WEEK_1, 8.0)])

    assert history.compare(Matchup("KC", "BUF", 2024, WEEK_2)) is None


def test_compare_lists_every_stat() -> None:
    history = TeamHistory(
        [
            make_team_game("KC", 2024, WEEK_1, 8.0),
            make_team_game("BUF", 2024, WEEK_1, 5.0),
        ]
    )

    comparisons = history.compare(Matchup("KC", "BUF", 2024, WEEK_2))

    assert comparisons == tuple(
        StatComparison(stat, 8.0, 5.0) for stat in COMPARED_STATS
    )


@pytest.mark.parametrize(("neutral", "advantage"), [(False, 1.0), (True, 0.0)])
def test_features_combine_differences_rest_and_site(
    neutral: bool, advantage: float
) -> None:
    matchup = Matchup("KC", "BUF", 2024, WEEK_2, neutral, rest_difference=3)
    comparisons = [StatComparison("a", 8.0, 5.0), StatComparison("b", None, 5.0)]

    features = build_features(matchup, comparisons, 0.25)

    assert features.stat_differences == (3.0, None)
    assert not features.is_complete
    assert features.as_vector() == [3.0, 0.0, 3.0, advantage, 0.25]
