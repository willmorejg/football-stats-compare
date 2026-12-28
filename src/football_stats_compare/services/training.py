"""Builds training examples from past games. Shared by two services."""

from collections.abc import Iterable

from football_stats_compare.compare.features import TeamHistory, build_features
from football_stats_compare.compare.strategies import Example
from football_stats_compare.models import Game, Matchup


def training_examples(
    games: Iterable[Game], history: TeamHistory, before_season: int
) -> list[Example]:
    """Describe completed games from earlier seasons, without ties.

    The first loaded season only supplies history for the next one.
    """
    decided = [game for game in games if game.is_completed and not game.is_tie]
    first_season = min((game.season for game in decided), default=before_season)
    examples = []
    for game in decided:
        if not first_season < game.season < before_season:
            continue
        matchup = Matchup.from_game(game)
        comparisons = history.compare(matchup)
        if comparisons is None:
            continue
        features = build_features(matchup, comparisons)
        if features.is_complete:
            examples.append(Example(features, game.home_won))
    return examples
