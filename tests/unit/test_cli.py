"""Tests for the command line entry point."""

from unittest.mock import patch

import pytest

from football_stats_compare import cli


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
    cli.main([])

    assert "usage: football-stats-compare" in capsys.readouterr().out


def test_unknown_argument_is_rejected() -> None:
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--nope"])

    assert exit_info.value.code == 2
