"""Tests for the quarterback ratings, with hand-checked numbers."""

from datetime import date

import pytest

from football_stats_compare.compare.quarterbacks import QuarterbackHistory
from football_stats_compare.models import QbGame

from .builders import make_game

WEEK_1, WEEK_2, WEEK_3 = (
    make_game(2024, week, qbs=("mahomes", "allen")) for week in (1, 2, 3)
)
LATER = date(2024, 12, 1)


def history(*rows: QbGame, recent_plays: int = 1000) -> QuarterbackHistory:
    return QuarterbackHistory(
        [WEEK_3, WEEK_1, WEEK_2],
        rows,
        recent_plays=recent_plays,
        unproven_rating=-0.1,
        unproven_plays=100,
    )


def test_rating_moves_from_unproven_to_his_own_results() -> None:
    ratings = history(
        QbGame(WEEK_1.game_id, "allen", 50, 20.0),
        QbGame(WEEK_2.game_id, "allen", 50, 10.0),
    )

    assert ratings.rating("allen", WEEK_1.game_date) == pytest.approx(-0.1)
    # (20 - 10) / (50 + 100)
    assert ratings.rating("allen", WEEK_2.game_date) == pytest.approx(10 / 150)
    # (20 + 10 - 10) / (100 + 100)
    assert ratings.rating("allen", LATER) == pytest.approx(0.1)


def test_unknown_quarterback_is_unproven() -> None:
    assert history().rating(None, LATER) == pytest.approx(-0.1)


def test_only_recent_plays_count() -> None:
    ratings = history(
        QbGame(WEEK_1.game_id, "allen", 50, 999.0),
        QbGame(WEEK_2.game_id, "allen", 50, 10.0),
        recent_plays=50,
    )

    # Week 2 alone: (10 - 10) / (50 + 100)
    assert ratings.rating("allen", LATER) == pytest.approx(0)


def test_missing_values_and_unknown_games_are_skipped() -> None:
    ratings = history(
        QbGame(WEEK_1.game_id, "allen", 50, None), QbGame("other", "allen", 50, 99.0)
    )

    assert ratings.rating("allen", LATER) == pytest.approx(-0.1)


def test_previous_starter_is_assumed_when_none_is_named() -> None:
    changed = make_game(2024, 2, qbs=("backup", None))
    ratings = QuarterbackHistory([WEEK_1, changed], [])

    first = ratings.starter(None, "KC", 2024, changed.game_date)
    second = ratings.starter(None, "KC", 2024, LATER)
    away = ratings.starter(None, "BUF", 2024, LATER)
    named = ratings.starter("mahomes", "KC", 2024, LATER)

    assert (first.player_id, first.assumed) == ("mahomes", True)
    assert second.player_id == "backup"
    assert away.player_id == "allen"
    assert (named.player_id, named.assumed) == ("mahomes", False)


def test_starter_from_long_ago_is_not_assumed() -> None:
    ratings = history()

    assert ratings.starter(None, "KC", 2025, date(2025, 9, 7)).player_id == "mahomes"
    assert ratings.starter(None, "KC", 2026, date(2026, 9, 7)).player_id is None
    assert ratings.starter(None, "LV", 2024, LATER).player_id is None
