"""Constants shared by more than one class."""

from typing import Final

FIRST_SEASON: Final = 1999

# Abbreviations that are not current, mapped to the current franchise.
TEAM_ALIASES: Final[dict[str, str]] = {
    "LAR": "LA",
    "OAK": "LV",
    "SD": "LAC",
    "STL": "LA",
}

# Stats stored for each team and game.
STORED_STATS: Final[tuple[str, ...]] = (
    "passing_epa",
    "rushing_epa",
    "turnovers",
    "sacks_suffered",
    "penalty_yards",
)

POINTS: Final = "points"
AGAINST_SUFFIX: Final = "_against"

# Stats compared, first for the team and then for its opponents.
STATS_FOR: Final[tuple[str, ...]] = (POINTS, *STORED_STATS)
COMPARED_STATS: Final[tuple[str, ...]] = (
    *STATS_FOR,
    *(f"{stat}{AGAINST_SUFFIX}" for stat in STATS_FOR),
)
