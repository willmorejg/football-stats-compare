"""Runs every service against the real nflverse files.

Run by hand: uv run pytest -m live --no-cov
"""

from collections.abc import Iterator
from pathlib import Path

import pytest

from football_stats_compare.compare.schedule import GameWeek
from football_stats_compare.ingest.source import NflverseSource
from football_stats_compare.services.evaluate import EvaluationService
from football_stats_compare.services.ingest import IngestService
from football_stats_compare.services.predict import PredictionService
from football_stats_compare.storage.database import Database

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def database(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Database]:
    directory: Path = tmp_path_factory.mktemp("data")
    with Database(directory / "football.duckdb") as opened:
        source = NflverseSource(directory / "raw")
        reports = list(IngestService(source, opened).ingest(range(2022, 2026)))
        assert [(report.games, report.stat_rows) for report in reports] == [
            (284, 568),
            (285, 570),
            (285, 570),
            (285, 570),
        ]
        yield opened


def test_predict_matches_published_scores(database: Database) -> None:
    # Before week 1 of 2025, Kansas City's averages cover only 2024. Published
    # scores: 385-326 over 17 games, then 23-14, 32-29 and 22-40 in the playoffs.
    prediction = PredictionService(database).predict("LAC", "KC", GameWeek(2025, 1))

    averages = {stat.stat: stat.away for stat in prediction.comparisons}
    assert averages["points"] == pytest.approx(462 / 20)
    assert averages["points_against"] == pytest.approx(409 / 20)
    assert prediction.matchup.neutral_site
    assert 0.5 <= prediction.win_probability < 1


def test_ratings_follow_quarterbacks_who_changed_teams(database: Database) -> None:
    # Week 1 of 2025: Aaron Rodgers had moved from the Jets to Pittsburgh, and
    # Justin Fields from Pittsburgh to the Jets.
    service = PredictionService(database)
    prediction = service.predict("NYJ", "PIT", GameWeek(2025, 1))
    unchanged = service.predict(
        "NYJ",
        "PIT",
        GameWeek(2025, 1),
        home_qb="Aaron Rodgers",
        away_qb="Justin Fields",
    )

    assert prediction.home_qb.name == "Justin Fields"
    assert prediction.away_qb.name == "Aaron Rodgers"
    assert not prediction.away_qb.assumed
    assert prediction.away_qb.rating == unchanged.home_qb.rating
    assert prediction.win_probability != unchanged.win_probability


def test_evaluate_beats_the_baseline(database: Database) -> None:
    result = EvaluationService(database).evaluate(2025, 2025)

    assert result.games == 284
    assert result.ties_excluded == 1
    assert result.model.accuracy > result.baseline.accuracy
