"""Loads past games to learn from. Shared by two services."""

from collections.abc import Iterable

from football_stats_compare.compare.matchups import MatchupComparer
from football_stats_compare.compare.strategies import Example
from football_stats_compare.errors import MissingDataError
from football_stats_compare.models import Game, Matchup
from football_stats_compare.storage.database import Database


def load_comparer(database: Database, games: Iterable[Game]) -> MatchupComparer:
    """Read the team and quarterback histories.

    Seasons stored before quarterbacks were added must be loaded again.
    """
    qb_games = database.qb_games()
    recorded = {row.game_id for row in qb_games}
    completed = [game for game in games if game.is_completed]
    outdated = {game.season for game in completed} - {
        game.season for game in completed if game.game_id in recorded
    }
    if outdated:
        raise MissingDataError(
            f"quarterbacks are missing for seasons {min(outdated)} to "
            f"{max(outdated)}; ingest them again"
        )
    return MatchupComparer.from_records(games, database.team_games(), qb_games)


def training_examples(
    games: Iterable[Game], comparer: MatchupComparer, before_season: int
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
        comparison = comparer.compare(Matchup.from_game(game))
        if comparison is not None and comparison.features.is_complete:
            examples.append(Example(comparison.features, game.home_won))
    return examples
