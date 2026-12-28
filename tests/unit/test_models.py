"""Tests for the game properties that decide results."""

import pytest

from football_stats_compare.models import Matchup

from .builders import make_game


@pytest.mark.parametrize(
    ("score", "completed", "tie", "home_won"),
    [
        ((24, 17), True, False, True),
        ((17, 24), True, False, False),
        ((20, 20), True, True, False),
        ((0, 0), True, True, False),
        ((None, None), False, False, False),
    ],
)
def test_game_result(
    score: tuple[int | None, int | None], completed: bool, tie: bool, home_won: bool
) -> None:
    game = make_game(score=score)

    assert (game.is_completed, game.is_tie, game.home_won) == (completed, tie, home_won)


@pytest.mark.parametrize(("rest", "expected"), [((10, 7), 3), ((None, 7), 0)])
def test_matchup_takes_rest_and_site_from_the_game(
    rest: tuple[int | None, int | None], expected: int
) -> None:
    matchup = Matchup.from_game(make_game(rest=rest, neutral=True))

    assert matchup.rest_difference == expected
    assert matchup.neutral_site
