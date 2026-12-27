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

Only the command line entry point exists so far. Everything marked **Planned** follows the layout in [CLAUDE.md](../CLAUDE.md).

### CLI Layer (`cli.py`)

- **Purpose**: Entry point for all user commands
- **Responsibility**: Parse arguments, delegate to services, format output for the user
- **Commands planned**: `ingest`, `predict`, `evaluate`
- **Status**: Scaffolded with `--version` and help; other commands added as services complete

### Storage Layer (`storage/`)

- **Purpose**: Read and write tables from/to DuckDB
- **Tables**:
  - `teams`: current franchise names and IDs
  - `team_aliases`: historical team abbreviations (e.g. `STL` → `LA`)
  - `games`: one row per game, with schedule, scores and rest days
  - `team_game_stats`: one row per team per game, with all stats from the source
- **Responsibility**: Create the tables, write loaded data without duplicates, read stats for a prediction
- **Status**: Planned

### Service Layer (`services/`)

- **Purpose**: One service for each feature: ingest, predict and evaluate
- **Responsibility**: Called by the CLI; coordinates the ingest, storage and compare packages
- **Status**: Planned

### Ingest (`ingest/`)

- **Purpose**: Fetch and load games and team stats from nflverse
- **Responsibility**: Download Parquet files to `data/`, check them, report issues
- **Data quality checks** (Chain of Responsibility pattern):
  - Team abbreviations differ: `stats_team` uses current ones; `schedules` uses historical ones. Join on `game_id` plus mapping.
  - Some zeros mean "not recorded": e.g., `passing_air_yards` and `def_qb_hits` in 2003. Load as missing.
  - 1999 has gaps: missing rows and blank teams. Report them.
- **Status**: Planned

### Comparison (`compare/`)

- **Purpose**: Compare two teams and predict the winner
- **Responsibility**: Calculate per-game averages and differences, run the prediction method. It does no I/O; the service passes the stats in
- **Status**: Planned

### Prediction Strategies (in `compare/`)

- **Purpose**: Encapsulate different prediction methods
- **Implementations**:
  - Logistic regression on stat differences (see [Comparison rules](spec.md#comparison-rules))
  - Home team baseline (for evaluation reference)
- **Pattern**: Strategy, so methods are interchangeable
- **Status**: Planned

### Evaluation (in `services/`)

- **Purpose**: Run predictions over past games and report accuracy
- **Responsibility**: Predict each game from 2023–2025, compare to actual outcomes, calculate metrics
- **Status**: Planned

## Design Patterns

| Pattern | Use |
|---|---|
| **Strategy** | Prediction methods (logistic regression, baseline). Different algorithms are interchangeable. |
| **Chain of Responsibility** | Ingest checks (team mapping, missing rows, zeros that mean "not recorded"). Each check is independent. |
| **Command** | CLI commands (`ingest`, `predict`, `evaluate`). Each is a request object. |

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
