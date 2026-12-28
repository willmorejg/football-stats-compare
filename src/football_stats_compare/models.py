"""Data passed between the layers."""

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Team:
    """A franchise, identified by its current abbreviation."""

    team_id: str
    name: str


@dataclass(frozen=True)
class Quarterback:
    """A player who has started or played at quarterback."""

    player_id: str
    name: str


@dataclass(frozen=True)
class Game:
    """One scheduled or completed game."""

    game_id: str
    season: int
    game_type: str
    week: int
    game_date: date
    home_team_id: str
    away_team_id: str
    home_score: int | None
    away_score: int | None
    neutral_site: bool
    home_rest: int | None
    away_rest: int | None
    home_qb_id: str | None = None
    away_qb_id: str | None = None

    @property
    def is_completed(self) -> bool:
        """Whether the game has a final score."""
        return self.home_score is not None and self.away_score is not None

    @property
    def is_tie(self) -> bool:
        """Whether the game ended level."""
        return self.is_completed and self.home_score == self.away_score

    @property
    def home_won(self) -> bool:
        """Whether the home team won."""
        return (
            self.home_score is not None
            and self.away_score is not None
            and self.home_score > self.away_score
        )

    @property
    def rest_difference(self) -> int:
        """Rest days of the home team minus those of the away team."""
        if self.home_rest is None or self.away_rest is None:
            return 0
        return self.home_rest - self.away_rest


@dataclass(frozen=True)
class TeamGameStats:
    """One team's stats in one game. Values follow the order of STORED_STATS."""

    game_id: str
    team_id: str | None
    values: tuple[float | None, ...]


@dataclass(frozen=True)
class QbGame:
    """One quarterback's passes, sacks and runs in one game."""

    game_id: str
    player_id: str
    plays: int
    epa: float | None


@dataclass(frozen=True)
class QbData:
    """One season of quarterbacks and their games."""

    quarterbacks: list[Quarterback]
    games: list[QbGame]


@dataclass(frozen=True)
class TeamGame:
    """One team's completed game. Stats follow the order of COMPARED_STATS."""

    team_id: str
    season: int
    game_date: date
    stats: tuple[float | None, ...]


@dataclass(frozen=True)
class IngestIssue:
    """A problem found in the source data."""

    game_id: str
    message: str


@dataclass
class SeasonBatch:
    """One season of source data on its way into storage."""

    season: int
    games: list[Game]
    stats: list[TeamGameStats]
    quarterbacks: list[Quarterback] = field(default_factory=list)
    qb_games: list[QbGame] = field(default_factory=list)
    issues: list[IngestIssue] = field(default_factory=list)

    def report(self, game_id: str, message: str) -> None:
        """Record a problem."""
        self.issues.append(IngestIssue(game_id, message))


@dataclass(frozen=True)
class SeasonReport:
    """What was loaded for one season."""

    season: int
    games: int
    stat_rows: int
    issues: tuple[IngestIssue, ...]


@dataclass(frozen=True)
class Matchup:
    """Two teams and the conditions they meet under."""

    home_team_id: str
    away_team_id: str
    season: int
    game_date: date
    neutral_site: bool = False
    rest_difference: int = 0
    home_qb_id: str | None = None
    away_qb_id: str | None = None

    @classmethod
    def from_game(cls, game: Game, neutral_site: bool = False) -> Matchup:
        """Describe a scheduled or completed game.

        `neutral_site` marks the game as neutral even if the schedule does not.
        """
        return cls(
            home_team_id=game.home_team_id,
            away_team_id=game.away_team_id,
            season=game.season,
            game_date=game.game_date,
            neutral_site=neutral_site or game.neutral_site,
            rest_difference=game.rest_difference,
            home_qb_id=game.home_qb_id,
            away_qb_id=game.away_qb_id,
        )


@dataclass(frozen=True)
class StatComparison:
    """One stat for both teams. None means the stat is missing."""

    stat: str
    home: float | None
    away: float | None


@dataclass(frozen=True)
class Starter:
    """A starting quarterback, rated in expected points added per play."""

    player_id: str | None
    rating: float
    assumed: bool


@dataclass(frozen=True)
class QbSummary:
    """A starting quarterback as shown to the user."""

    name: str | None
    rating: float
    assumed: bool


@dataclass(frozen=True)
class Prediction:
    """The predicted result of a game."""

    matchup: Matchup
    home_team: Team
    away_team: Team
    winner: Team
    win_probability: float
    comparisons: tuple[StatComparison, ...]
    home_qb: QbSummary
    away_qb: QbSummary


@dataclass(frozen=True)
class Score:
    """How well one method predicted a set of games."""

    accuracy: float
    brier_score: float


@dataclass(frozen=True)
class Evaluation:
    """How the model did next to the baseline."""

    first_season: int
    last_season: int
    games: int
    ties_excluded: int
    not_predicted: int
    model: Score
    baseline: Score
