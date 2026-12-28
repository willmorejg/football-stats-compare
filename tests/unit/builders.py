"""Builds test data with sensible defaults."""

from datetime import date, timedelta

from football_stats_compare.constants import COMPARED_STATS, STORED_STATS
from football_stats_compare.models import (
    Game,
    QbGame,
    Quarterback,
    Team,
    TeamGame,
    TeamGameStats,
)

TEAMS = [
    Team("BUF", "Buffalo Bills"),
    Team("KC", "Kansas City Chiefs"),
    Team("LV", "Las Vegas Raiders"),
]
SEASON_OPENING = (9, 7)
QUARTERBACKS = [
    Quarterback("allen", "Josh Allen"),
    Quarterback("mahomes", "Pat Mahomes"),
]
STARTERS = {"BUF": "allen", "KC": "mahomes"}


def make_game(
    season: int = 2024,
    week: int = 1,
    home: str = "KC",
    away: str = "BUF",
    score: tuple[int | None, int | None] = (24, 17),
    neutral: bool = False,
    rest: tuple[int | None, int | None] = (7, 7),
    game_id: str | None = None,
    qbs: tuple[str | None, str | None] = (None, None),
) -> Game:
    opening = date(season, *SEASON_OPENING)
    return Game(
        game_id=game_id or f"{season}_{week:02}_{away}_{home}",
        season=season,
        game_type="REG",
        week=week,
        game_date=opening + timedelta(weeks=week - 1),
        home_team_id=home,
        away_team_id=away,
        home_score=score[0],
        away_score=score[1],
        neutral_site=neutral,
        home_rest=rest[0],
        away_rest=rest[1],
        home_qb_id=qbs[0],
        away_qb_id=qbs[1],
    )


def make_stats(
    game_id: str = "2024_01_BUF_KC",
    team: str | None = "KC",
    values: tuple[float | None, ...] = (5.0, 1.0, 2, 3, 40),
) -> TeamGameStats:
    assert len(values) == len(STORED_STATS)
    return TeamGameStats(game_id, team, values)


def make_team_game(
    team: str, season: int, played: date, value: float | None
) -> TeamGame:
    """A team's game where every compared stat has the same value."""
    return TeamGame(team, season, played, (value,) * len(COMPARED_STATS))


def make_league(
    seasons: range, weeks: int = 6
) -> tuple[list[Game], list[TeamGame], list[QbGame]]:
    """KC and BUF meet weekly. KC is stronger but loses every third game."""
    games, team_games, qb_games = [], [], []
    for season in seasons:
        for week in range(1, weeks + 1):
            at_home = week % 2 == 0
            home, away = ("KC", "BUF") if at_home else ("BUF", "KC")
            kc_wins = week % 3 != 0
            score = (24, 17) if at_home == kc_wins else (17, 24)
            qbs = (STARTERS[home], STARTERS[away])
            game = make_game(season, week, home, away, score, qbs=qbs)
            games.append(game)
            team_games += [
                make_team_game("KC", season, game.game_date, 10.0 if kc_wins else 6.0),
                make_team_game("BUF", season, game.game_date, 4.0 if kc_wins else 7.0),
            ]
            qb_games += [
                QbGame(game.game_id, "mahomes", 40, 8.0),
                QbGame(game.game_id, "allen", 40, 2.0),
            ]
    return games, team_games, qb_games
