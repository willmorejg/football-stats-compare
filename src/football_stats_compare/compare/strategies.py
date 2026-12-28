"""Interchangeable prediction methods (Strategy)."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from football_stats_compare.compare.features import Features
from football_stats_compare.errors import MissingDataError

EVEN_CHANCE: Final = 0.5


@dataclass(frozen=True)
class Example:
    """A past game to learn from."""

    features: Features
    home_won: bool


class PredictionStrategy(ABC):
    """A way to predict the chance that the home team wins."""

    def fit(self, examples: Sequence[Example]) -> None:
        """Learn from past games, which must include home wins and losses."""
        if len({example.home_won for example in examples}) < len((True, False)):
            raise MissingDataError(
                "not enough earlier games to learn from; ingest more seasons"
            )
        self._learn(examples)

    @abstractmethod
    def _learn(self, examples: Sequence[Example]) -> None:
        """Learn from a checked set of games."""

    @abstractmethod
    def home_win_probability(self, features: Features) -> float:
        """Estimate the chance that the home team wins."""


class HomeTeamStrategy(PredictionStrategy):
    """The baseline: always picks the home team."""

    def __init__(self) -> None:
        self._home_win_rate = EVEN_CHANCE

    def _learn(self, examples: Sequence[Example]) -> None:
        wins = sum(example.home_won for example in examples)
        self._home_win_rate = max(wins / len(examples), EVEN_CHANCE)

    def home_win_probability(self, features: Features) -> float:
        """Return the share of past games won by the home team."""
        return self._home_win_rate


class LogisticRegressionStrategy(PredictionStrategy):
    """Weighs the differences between the two teams.

    There is no intercept and no centring, so swapping the teams at a neutral
    site gives the opposite result.
    """

    REGULARISATION: Final = 1.0
    MAX_ITERATIONS: Final = 1000

    def __init__(self, regularisation: float = REGULARISATION) -> None:
        self._model = make_pipeline(
            StandardScaler(with_mean=False),
            LogisticRegression(
                alpha=regularisation, fit_intercept=False, max_iter=self.MAX_ITERATIONS
            ),
            memory=None,
        )

    def _learn(self, examples: Sequence[Example]) -> None:
        self._model.fit(
            [example.features.as_vector() for example in examples],
            [example.home_won for example in examples],
        )

    def home_win_probability(self, features: Features) -> float:
        """Apply the fitted model."""
        home_win_column = list(self._model.classes_).index(True)
        probabilities = self._model.predict_proba([features.as_vector()])
        return float(probabilities[0][home_win_column])
