"""Tests for the command line, with the services mocked."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from football_stats_compare import cli
from football_stats_compare.compare.schedule import GameDay, GameTime, GameWeek
from football_stats_compare.errors import MissingDataError
from football_stats_compare.models import (
    Evaluation,
    IngestIssue,
    Matchup,
    Prediction,
    QbSummary,
    Score,
    SeasonReport,
    StatComparison,
)

from .builders import TEAMS

COMMANDS = "football_stats_compare.commands"
BUFFALO, KANSAS_CITY, _ = TEAMS
PREDICT = ["predict", "--home", "KC", "--away", "BUF"]


@pytest.fixture(autouse=True)
def database() -> Iterator[Mock]:
    with patch(f"{COMMANDS}.Database") as mock:
        yield mock


def test_version_prints_the_installed_version(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with (
        patch.object(cli, "version", return_value="9.8.7"),
        pytest.raises(SystemExit) as exit_info,
    ):
        cli.main(["--version"])

    assert exit_info.value.code == 0
    assert capsys.readouterr().out == "football-stats-compare 9.8.7\n"


def test_no_arguments_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main([]) == 0

    output = capsys.readouterr().out
    assert "usage: football-stats-compare" in output
    assert all(name in output for name in ("ingest", "predict", "evaluate"))


def test_ingest_prints_a_report(
    capsys: pytest.CaptureFixture[str], database: Mock, tmp_path: Path
) -> None:
    report = SeasonReport(1999, 259, 516, (IngestIssue("some_game", "a problem"),))
    with patch(f"{COMMANDS}.IngestService") as service:
        service.return_value.ingest.return_value = [report]
        code = cli.main(["ingest", "--seasons", "1999", "--data-dir", str(tmp_path)])

    assert code == 0
    database.assert_called_once_with(tmp_path / "football.duckdb")
    service.return_value.ingest.assert_called_once_with(range(1999, 2000))
    assert capsys.readouterr().out == (
        "1999: 259 games, 516 stat rows, 1 issues\n  some_game: a problem\n"
    )


@pytest.mark.parametrize(
    ("arguments", "when", "neutral"),
    [
        (["--season", "2026", "--week", "10"], GameWeek(2026, 10), False),
        (["--date", "2027-02-14", "--neutral"], GameDay(date(2027, 2, 14)), True),
    ],
)
def test_predict_prints_the_winner_and_stats(
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
    when: GameTime,
    neutral: bool,
) -> None:
    prediction = Prediction(
        matchup=Matchup("KC", "BUF", 2026, date(2026, 11, 12), neutral),
        home_team=KANSAS_CITY,
        away_team=BUFFALO,
        winner=BUFFALO,
        win_probability=0.5312,
        comparisons=(
            StatComparison("passing_epa", 4.291, None),
            StatComparison("points_against", 0.0, 21.5),
        ),
        home_qb=QbSummary("Pat Mahomes", 0.0661, assumed=False),
        away_qb=QbSummary(None, -0.15, assumed=True),
    )
    with patch(f"{COMMANDS}.PredictionService") as service:
        service.return_value.predict.return_value = prediction
        assert cli.main([*PREDICT, *arguments, "--home-qb", "Pat Mahomes"]) == 0

    service.return_value.predict.assert_called_once_with(
        "KC", "BUF", when, neutral, home_qb="Pat Mahomes", away_qb=None
    )
    lines = capsys.readouterr().out.splitlines()
    site = "neutral site" if neutral else "home field"
    assert lines[0] == f"Buffalo Bills at Kansas City Chiefs, 2026-11-12 ({site})"
    assert lines[1] == "Predicted winner: Buffalo Bills (53.1%)"
    assert lines[4].split() == ["KC", "Pat", "Mahomes", "+0.066"]
    assert lines[5].split()[:3] == ["BUF", "unknown", "-0.150"]
    assert "assumed" in lines[5]
    assert lines[8].split() == ["passing", "EPA", "4.29", "missing"]
    assert lines[9].split() == ["opponents'", "points", "0.00", "21.50"]


def test_evaluate_prints_both_scores(capsys: pytest.CaptureFixture[str]) -> None:
    result = Evaluation(
        2023, 2025, 854, 1, 0, Score(0.644, 0.219), Score(0.549, 0.2478)
    )
    with patch(f"{COMMANDS}.EvaluationService") as service:
        service.return_value.evaluate.return_value = result
        assert cli.main(["evaluate", "--seasons", "2023-2025"]) == 0

    service.return_value.evaluate.assert_called_once_with(2023, 2025)
    output = capsys.readouterr().out
    assert "854 games (ties excluded: 1, without enough data: 0)" in output
    assert "64.4%" in output
    assert "54.9%" in output


def test_expected_errors_are_shown_without_a_traceback(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with patch(f"{COMMANDS}.EvaluationService") as service:
        service.return_value.evaluate.side_effect = MissingDataError("nothing loaded")
        code = cli.main(["evaluate", "--seasons", "2024"])

    assert code == 1
    assert capsys.readouterr().err == "error: nothing loaded\n"


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["--nope"], "unrecognized arguments"),
        (["ingest", "--seasons", "abc"], "is not a season"),
        (["ingest", "--seasons", "2025-2020"], "ends before it starts"),
        (["ingest", "--seasons", "1998"], "data starts in 1999"),
        ([*PREDICT, "--date", "soon"], "is not a date"),
        ([*PREDICT, "--week", "3"], "use --season with --week"),
        ([*PREDICT, "--season", "2026", "--date", "2026-12-31"], "or --date alone"),
    ],
)
def test_invalid_options_are_rejected(
    capsys: pytest.CaptureFixture[str], arguments: list[str], message: str
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        cli.main(arguments)

    assert exit_info.value.code == 2
    assert message in capsys.readouterr().err
