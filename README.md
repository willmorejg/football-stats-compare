# football-stats-compare

[![Build](https://github.com/willmorejg/football-stats-compare/actions/workflows/build.yml/badge.svg)](https://github.com/willmorejg/football-stats-compare/actions/workflows/build.yml)
[![Quality gate](https://sonarcloud.io/api/project_badges/measure?project=willmorejg_football-stats-compare&metric=alert_status)](https://sonarcloud.io/dashboard?id=willmorejg_football-stats-compare)
[![Coverage](https://sonarcloud.io/api/project_badges/measure?project=willmorejg_football-stats-compare&metric=coverage)](https://sonarcloud.io/dashboard?id=willmorejg_football-stats-compare)

Compares NFL teams on per-game stats to predict the winner of a game before it
is played, with a win probability.

## Status

Early development. The project is set up, but it cannot load data or make
predictions yet.

- [x] Project setup, tests and code scanning
- [ ] Load NFL games and team stats, 1999 to current
- [ ] Predict the winner of one game
- [ ] Measure accuracy against always picking the home team

See [docs/spec.md](docs/spec.md) for the full plan.

## Setup

You need [uv](https://docs.astral.sh/uv/) and Git. uv installs Python 3.14 if you
don't have it.

```bash
git clone https://github.com/willmorejg/football-stats-compare.git
cd football-stats-compare
uv sync
uv run football-stats-compare --version
```

## Development

Turn on the git hooks once per clone:

```bash
git config core.hooksPath .githooks
```

- **Before a commit** that changes code or configuration, the `update-docs` skill
  updates `docs/`. If it changes anything, the commit stops so you can review it.
  This needs [Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli),
  signed in; without it, the check is skipped. To skip it once, use
  `SKIP_DOCS=1 git commit`.
- **Before a push**, lint and the mocked tests run.

| Task | Command |
|---|---|
| Mocked tests with coverage (85% minimum) | `uv run pytest --cov` |
| Live tests, run by hand (none yet) | `uv run pytest -m live --no-cov` |
| Full documentation review | `.github/skills/update-docs/scripts/run.sh full` |
| Lint and format | `uv run ruff check --fix && uv run ruff format` |

Coding conventions are in [CLAUDE.md](CLAUDE.md).

## Data

The project will use data from [nflverse](https://github.com/nflverse/nflverse-data),
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No NFL
data is stored in this repository.

This project is not affiliated with or endorsed by the NFL or nflverse.

## License

Copyright 2026 James G Willmore

Licensed under the [Apache License 2.0](LICENSE).
