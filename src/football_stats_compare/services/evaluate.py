"""Measures predictions against past games."""

from collections.abc import Callable

from football_stats_compare.compare.features import TeamHistory, build_features
from football_stats_compare.compare.scoring import score
from football_stats_compare.compare.strategies import (
    HomeTeamStrategy,
    LogisticRegressionStrategy,
    PredictionStrategy,
)
from football_stats_compare.errors import MissingDataError
from football_stats_compare.models import Evaluation, Matchup, Score
from football_stats_compare.services.training import training_examples
from football_stats_compare.storage.database import Database


class EvaluationService:
    """Predicts past games and compares the result with the baseline."""

    def __init__(
        self,
        database: Database,
        strategy_factory: Callable[[], PredictionStrategy] = LogisticRegressionStrategy,
    ) -> None:
        self._database = database
        self._strategy_factory = strategy_factory

    def evaluate(self, first_season: int, last_season: int) -> Evaluation:
        """Test on a range of seasons after learning only from earlier ones."""
        games = self._database.games()
        completed = [
            game
            for game in games
            if game.is_completed and first_season <= game.season <= last_season
        ]
        absent = set(range(first_season, last_season + 1)) - {
            game.season for game in completed
        }
        if absent:
            seasons = ", ".join(str(season) for season in sorted(absent))
            raise MissingDataError(f"no results loaded for: {seasons}; ingest first")

        history = TeamHistory(self._database.team_games())
        decided = [game for game in completed if not game.is_tie]
        features = []
        home_wins = []
        for game in decided:
            matchup = Matchup.from_game(game)
            comparisons = history.compare(matchup)
            if comparisons is not None:
                features.append(build_features(matchup, comparisons))
                home_wins.append(game.home_won)

        examples = training_examples(games, history, first_season)

        def test(strategy: PredictionStrategy) -> Score:
            strategy.fit(examples)
            chances = [strategy.home_win_probability(item) for item in features]
            return score(chances, home_wins)

        return Evaluation(
            first_season=first_season,
            last_season=last_season,
            games=len(features),
            ties_excluded=len(completed) - len(decided),
            not_predicted=len(decided) - len(features),
            model=test(self._strategy_factory()),
            baseline=test(HomeTeamStrategy()),
        )
