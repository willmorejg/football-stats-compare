"""Predicts the winner of one game."""

from collections.abc import Callable
from dataclasses import replace

from football_stats_compare.compare.features import TeamHistory, build_features
from football_stats_compare.compare.schedule import GameTime
from football_stats_compare.compare.strategies import (
    EVEN_CHANCE,
    LogisticRegressionStrategy,
    PredictionStrategy,
)
from football_stats_compare.errors import (
    InvalidMatchupError,
    MissingDataError,
    UnknownTeamError,
)
from football_stats_compare.models import Game, Matchup, Prediction, Team
from football_stats_compare.services.training import training_examples
from football_stats_compare.storage.database import Database


class PredictionService:
    """Compares two teams using only games played before they meet."""

    def __init__(
        self,
        database: Database,
        strategy_factory: Callable[[], PredictionStrategy] = LogisticRegressionStrategy,
    ) -> None:
        self._database = database
        self._strategy_factory = strategy_factory

    def predict(
        self, home: str, away: str, when: GameTime, neutral_site: bool = False
    ) -> Prediction:
        """Predict a game from the schedule, or one that is made up."""
        home_team, away_team = self._find_team(home), self._find_team(away)
        if home_team == away_team:
            raise InvalidMatchupError("the home and away teams are the same")
        games = self._database.games()
        matchup = self._matchup(home_team, away_team, when, neutral_site, games)
        history = TeamHistory(self._database.team_games())
        comparisons = history.compare(matchup)
        if comparisons is None:
            raise MissingDataError(
                f"no earlier games for one of the teams in seasons "
                f"{matchup.season - 1} and {matchup.season}; ingest them first"
            )
        strategy = self._strategy_factory()
        strategy.fit(training_examples(games, history, matchup.season))
        chance = strategy.home_win_probability(build_features(matchup, comparisons))
        home_wins = chance >= EVEN_CHANCE
        return Prediction(
            matchup=matchup,
            home_team=home_team,
            away_team=away_team,
            winner=home_team if home_wins else away_team,
            win_probability=chance if home_wins else 1 - chance,
            comparisons=comparisons,
        )

    def _find_team(self, name: str) -> Team:
        teams = self._database.teams()
        if not teams:
            raise MissingDataError("no data has been loaded; run ingest first")
        wanted = name.strip().upper()
        team_id = self._database.aliases().get(wanted, wanted)
        for team in teams:
            if team_id in (team.team_id, team.name.upper()):
                return team
        known = ", ".join(team.team_id for team in teams)
        raise UnknownTeamError(f"unknown team {name!r}; use one of: {known}")

    @staticmethod
    def _matchup(
        home: Team,
        away: Team,
        when: GameTime,
        neutral_site: bool,
        games: list[Game],
    ) -> Matchup:
        scheduled = [game for game in games if when.includes(game)]
        for game in scheduled:
            if (game.home_team_id, game.away_team_id) == (home.team_id, away.team_id):
                matchup = Matchup.from_game(game)
                return replace(
                    matchup, neutral_site=neutral_site or matchup.neutral_site
                )
        return Matchup(
            home_team_id=home.team_id,
            away_team_id=away.team_id,
            season=when.season,
            game_date=when.first_date(scheduled),
            neutral_site=neutral_site,
        )
