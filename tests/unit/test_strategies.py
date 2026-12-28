"""Tests for the prediction methods and their scores."""

import pytest

from football_stats_compare.compare.features import Features
from football_stats_compare.compare.scoring import score
from football_stats_compare.compare.strategies import (
    Example,
    HomeTeamStrategy,
    LogisticRegressionStrategy,
    PredictionStrategy,
)
from football_stats_compare.errors import MissingDataError


def example(difference: float, home_won: bool) -> Example:
    return Example(Features((difference,), 0.0, 1.0, 0.0), home_won)


EXAMPLES = [
    example(3.0, True),
    example(2.0, True),
    example(-1.0, True),
    example(1.0, False),
    example(-2.0, False),
]


def test_baseline_always_picks_the_home_team() -> None:
    strategy = HomeTeamStrategy()

    strategy.fit(EXAMPLES)
    assert strategy.home_win_probability(EXAMPLES[-1].features) == 0.6

    strategy.fit([example(0, True), example(0, False), example(0, False)])
    assert strategy.home_win_probability(EXAMPLES[-1].features) == 0.5


def test_logistic_regression_favours_the_better_team() -> None:
    strategy = LogisticRegressionStrategy()
    strategy.fit(EXAMPLES)

    better = strategy.home_win_probability(Features((3.0,), 0.0, 1.0, 0.0))
    worse = strategy.home_win_probability(Features((-3.0,), 0.0, 1.0, 0.0))

    assert 0 < worse < 0.5 < better < 1


def test_order_of_teams_does_not_matter_at_a_neutral_site() -> None:
    strategy = LogisticRegressionStrategy()
    strategy.fit(EXAMPLES)

    one_way = strategy.home_win_probability(Features((3.0,), 2.0, 0.0, 0.0))
    other_way = strategy.home_win_probability(Features((-3.0,), -2.0, 0.0, 0.0))

    assert one_way + other_way == pytest.approx(1)


@pytest.mark.parametrize("strategy", [HomeTeamStrategy(), LogisticRegressionStrategy()])
@pytest.mark.parametrize("examples", [[], [example(1.0, True)]])
def test_too_few_examples_are_rejected(
    strategy: PredictionStrategy, examples: list[Example]
) -> None:
    with pytest.raises(MissingDataError, match="ingest more seasons"):
        strategy.fit(examples)


def test_score_matches_a_hand_checked_example() -> None:
    result = score([0.8, 0.6, 0.3, 0.5], [True, False, False, True])

    assert result.accuracy == 0.75
    # (0.04 + 0.36 + 0.09 + 0.25) / 4
    assert result.brier_score == pytest.approx(0.185)
