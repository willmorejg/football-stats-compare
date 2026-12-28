"""Errors that are shown to the user without a traceback."""


class FootballStatsError(Exception):
    """Base class for expected errors."""


class SourceError(FootballStatsError):
    """The data source could not be read."""


class UnknownTeamError(FootballStatsError):
    """A team name does not match any team."""


class UnknownPlayerError(FootballStatsError):
    """A name does not match any quarterback."""


class InvalidMatchupError(FootballStatsError):
    """The two teams cannot play each other."""


class StorageError(FootballStatsError):
    """The database could not be opened."""


class MissingDataError(FootballStatsError):
    """The data needed for a request has not been loaded."""
