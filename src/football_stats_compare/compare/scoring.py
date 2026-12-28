"""Measures how good a set of predictions was."""

from collections.abc import Sequence

from football_stats_compare.compare.strategies import EVEN_CHANCE
from football_stats_compare.models import Score


def score(probabilities: Sequence[float], home_wins: Sequence[bool]) -> Score:
    """Compare home win probabilities with what happened.

    The Brier score is the mean squared error of the probabilities: lower is
    better, and always saying 50% scores 0.25.
    """
    pairs = list(zip(probabilities, home_wins, strict=True))
    correct = sum((chance >= EVEN_CHANCE) == won for chance, won in pairs)
    squared_errors = sum((chance - won) ** 2 for chance, won in pairs)
    return Score(correct / len(pairs), squared_errors / len(pairs))
