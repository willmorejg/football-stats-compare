"""Predicts the winner of one game."""

from collections.abc import Callable
from dataclasses import replace

from football_stats_compare.compare.schedule import GameTime
from football_stats_compare.compare.strategies import (
    EVEN_CHANCE,
    LogisticRegressionStrategy,
    PredictionStrategy,
)
from football_stats_compare.errors import (
    InvalidMatchupError,
    MissingDataError,
    UnknownPlayerError,
    UnknownTeamError,
)
from football_stats_compare.models import (
    Game,
    Matchup,
    Prediction,
    QbSummary,
    Quarterback,
    Starter,
    Team,
)
from football_stats_compare.services.training import load_comparer, training_examples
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
        self,
        home: str,
        away: str,
        when: GameTime,
        neutral_site: bool = False,
        *,
        home_qb: str | None = None,
        away_qb: str | None = None,
    ) -> Prediction:
        """Predict a game from the schedule, or one that is made up.

        A quarterback given by name replaces the scheduled starter.
        """
        home_team, away_team = self._find_team(home), self._find_team(away)
        if home_team == away_team:
            raise InvalidMatchupError("the home and away teams are the same")
        games = self._database.games()
        quarterbacks = self._database.quarterbacks()
        matchup = self._matchup(home_team, away_team, when, neutral_site, games)
        matchup = replace(
            matchup,
            home_qb_id=self._find_qb(home_qb, quarterbacks) or matchup.home_qb_id,
            away_qb_id=self._find_qb(away_qb, quarterbacks) or matchup.away_qb_id,
        )
        comparer = load_comparer(self._database, games)
        comparison = comparer.compare(matchup)
        if comparison is None:
            raise MissingDataError(
                f"no earlier games for one of the teams in seasons "
                f"{matchup.season - 1} and {matchup.season}; ingest them first"
            )
        strategy = self._strategy_factory()
        strategy.fit(training_examples(games, comparer, matchup.season))
        chance = strategy.home_win_probability(comparison.features)
        home_wins = chance >= EVEN_CHANCE
        names = {qb.player_id: qb.name for qb in quarterbacks}
        return Prediction(
            matchup=matchup,
            home_team=home_team,
            away_team=away_team,
            winner=home_team if home_wins else away_team,
            win_probability=chance if home_wins else 1 - chance,
            comparisons=comparison.stats,
            home_qb=self._summarise(comparison.home_starter, names),
            away_qb=self._summarise(comparison.away_starter, names),
        )

    @staticmethod
    def _summarise(starter: Starter, names: dict[str, str]) -> QbSummary:
        return QbSummary(names.get(starter.player_id), starter.rating, starter.assumed)

    @staticmethod
    def _find_qb(name: str | None, quarterbacks: list[Quarterback]) -> str | None:
        if name is None:
            return None
        wanted = name.strip().casefold()
        matches = [qb for qb in quarterbacks if (qb.name or "").casefold() == wanted]
        if len(matches) != 1:
            raise UnknownPlayerError(
                f"{len(matches)} quarterbacks are named {name!r}; "
                "use the full name, such as 'Patrick Mahomes'"
            )
        return matches[0].player_id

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
