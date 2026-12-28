# Architecture

## Overview

The system ingests NFL team stats from nflverse, stores them in DuckDB, and uses logistic regression to predict game outcomes. It runs as a command-line interface for a single user.

## Technology Stack

- **Language**: Python 3.14
- **Package manager**: uv (never pip directly)
- **Data source**: nflverse (1999 to current season)
- **Storage**: DuckDB + Parquet
- **Interface**: CLI
- **Prediction model**: scikit-learn logistic regression
- **Quality checks**: pytest (mocked and live tests), ruff (lint/format), SonarQube Cloud (code quality)
- **Licence**: Apache-2.0

## Components

```mermaid
flowchart TD
    cli[cli.py and commands.py] --> services[services/]
    services --> ingest[ingest/]
    services --> storage[storage/]
    services --> compare[compare/]
    ingest --> nflverse[(nflverse)]
    storage --> duckdb[(DuckDB file)]
```

| Component | Responsibility |
|---|---|
| `cli.py` | Builds the parser, runs the chosen command, turns expected errors into a message and exit code 1 |
| `commands.py` | One class for each command: its options, the service it runs and how the result is printed |
| `services/ingest.py` | Loads seasons: download, check, store, report |
| `services/predict.py` | Finds the teams and the game, then predicts the winner |
| `services/evaluate.py` | Predicts past seasons and scores the result next to the baseline |
| `services/training.py` | Loads the histories and builds training examples; used by predict and evaluate |
| `ingest/source.py` | Downloads the nflverse Parquet files and reads them with DuckDB |
| `ingest/checks.py` | Corrects and reports problems in a season's data |
| `storage/database.py` | Creates the tables, replaces a season in one transaction, reads games and stats |
| `compare/features.py` | Averages each team's earlier games and calculates the differences. Does no I/O |
| `compare/quarterbacks.py` | Rates each starter on his own earlier plays, and finds a team's previous starter. Does no I/O |
| `compare/matchups.py` | Combines the team and quarterback histories into the numbers a prediction method sees |
| `compare/schedule.py` | Says when a game is played, by week or by date |
| `compare/strategies.py` | Prediction methods: logistic regression and the home-team baseline |
| `compare/scoring.py` | Accuracy and Brier score |
| `models.py`, `errors.py`, `constants.py` | Data, errors and constants shared by the layers |

### Keeping later results out of predictions

- `TeamHistory` and `QuarterbackHistory` only use games dated before the one being predicted.
- Prediction methods only learn from seasons before that game's season.

## Design Patterns

| Pattern | Use |
|---|---|
| **Strategy** | Prediction methods (`PredictionStrategy`) and ways to give a game's time (`GameTime`). Each can be swapped without changing the services. |
| **Chain of Responsibility** | Ingest checks (`IngestCheck`): blank teams, team mapping, rows without a game, duplicates, zeros that mean "not recorded", missing values, wrong starters, missing rows. Each handles one problem and passes the season on. |
| **Command** | CLI commands (`ingest`, `predict`, `evaluate`), listed in `COMMANDS`. |

A single guard clause stays an `if`.

## Constants

- Used by one class: a constant on that class
- Used by several: `constants.py`. Python loads a module once, so it acts as a singleton.

## Tests

Every public function in `services/` has a mocked unit test, and a live test where possible.

| Type | Runs | Uses | Coverage |
|---|---|---|---|
| Mocked | Automatically: git pre-push hook, GitHub Actions | Mocks, saved fixtures, no network | 85% minimum overall |
| Live | Ad hoc, by hand with `pytest -m live --no-cov` | Real nflverse files | Optional |

## Quality Checks

- **Lint and format**: `ruff check --fix && ruff format`
- **Mocked tests**: `pytest --cov` (must be 85% coverage)
- **SonarQube**: Runs from GitHub Actions on pushes to `main` and PRs. Quality gate requires 80% coverage on new code.
- **Git hooks**:
  - `pre-commit`: Updates docs with the Copilot skill; stops if docs changed (must review first)
  - `pre-push`: Runs lint and mocked tests

## Workflow

```
1. Developer makes code changes
   ↓
2. Pre-commit hook: update-docs skill checks docs/ against staged changes
   ↓
   If docs changed: commit stops, developer reviews and re-commits
   ↓
3. Pre-push hook: lint and mocked tests run
   ↓
   If lint or tests fail: push blocked
   ↓
4. Push to main, or open a pull request
   ↓
5. GitHub Actions: runs lint, tests, and SonarQube scan
   ↓
   If the quality gate fails: the build fails. After a push to main,
   the code is already there, so fix it in a new commit
```
