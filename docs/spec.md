# football-stats-compare: spec

Status: draft. `TODO(...)` marks an undecided item.

## Purpose

- Problem: ingest NFL stats and compare two teams to predict the outcome of a game before it is played
- Users: single
- Success looks like: predicts winners more accurately than always picking the home team (see Evaluation)

## Scope

In scope for v1:

- Sport: American football
- Level: NFL
- Games: regular season and playoffs
- Seasons covered: 1999 to current
- What is compared: team vs team, using per-game team stats and the starting quarterbacks
- Result: predicted winner and win probability

Out of scope for v1:

- Live scores and in-game predictions
- Players other than the starting quarterbacks (candidate for later)
- Predicted points for each team (candidate for v2)
- Injuries and weather

## Features

### 1. Ingest stats

Load games and team stats from the source into storage.

- [x] Loads one season, or a range of seasons, with one command
- [x] Re-running a load creates no duplicates
- [x] Reports rows that are missing or malformed
- [x] Every team stat row joins to a game, or is reported

### 2. Predict a game

Compare two teams and predict the winner.

- Input: home team, away team, and the date or week; options for a neutral site and either starting quarterback
- Output: predicted winner, win probability, the starting quarterbacks with their ratings, and the stats compared
- [x] Uses only games played before the one being predicted
- [x] The stats shown match a hand-checked example
- [x] Unknown team names give a clear error
- [x] Missing stats show as missing, not as zero
- [x] A quarterback's rating follows him to a new team

### 3. Evaluate

Run the prediction over past games and report how well it did.

- [x] Reports accuracy and Brier score next to the baseline
- [x] Reports the number of games, ties excluded

## Interface

CLI. Commands:

- `football-stats-compare ingest --seasons 1999-2026`
- `football-stats-compare predict --home KC --away BUF --season 2026 --week 10`
- `football-stats-compare evaluate --seasons 2023-2025`

Options:

- `predict` takes `--date 2027-02-14` instead of `--season` and `--week`, and `--neutral` for a neutral site
- `predict` takes `--home-qb` and `--away-qb`, a full name, to replace the scheduled starter
- Teams can be given as a current abbreviation, an old one or a full name
- `--data-dir` changes where data is kept; the default is `data`
- A game on the schedule uses its real site and rest days. A made-up game assumes equal rest

## Data source

Checked 2026-12-27.

- Source: nflverse, https://github.com/nflverse/nflverse-data/releases
- Datasets: `teams` (names), `schedules` (games, scores and starting quarterbacks), `stats_team` (`stats_team_week_<season>`, one row per team per game) and `stats_player` (`stats_player_week_<season>`, one row per player per game)
- Coverage: 1999 to the current season, regular season and playoffs
- Access: public download, no API key. Download the Parquet files to `data/` and read them with DuckDB
- Licence: CC-BY 4.0, so credit nflverse if results are published
- Update frequency: both datasets are updated during the season; see https://status.nflverse.com

Known issues to handle in ingest:

- **Team abbreviations differ.** `stats_team` uses current ones for every season (`LA`, `LAC`, `LV`); `schedules` uses the ones from that time (`STL`, `SD`, `OAK`). Join on `game_id` plus the mapped team.
- **Some zeros mean "not recorded".** For example, `passing_air_yards` and `def_qb_hits` are zero in nearly every 2003 row. Load these as missing.
- **Some games have no stats.** `1999_01_BAL_STL`, `2000_03_SD_KC` and `2000_06_BUF_MIA` have no team rows. `1999_09_PHI_CAR` has an extra row with a blank team. Their scores still count.
- **Some listed starters did not play.** 61 of about 15,000, such as Marcus Mariota for Washington in several 2024 games. Ingest reports them, and the previous starter is assumed.
- **Some starters have the wrong name.** The ID is right, so names come from `stats_player`.

The stats loaded so far have no false zeros. The check guards against them if more stats are added.

## Data model

| Table | One row per | Key columns |
|---|---|---|
| `teams` | franchise | `team_id` (current abbreviation), `name` |
| `team_aliases` | historical abbreviation | `alias`, `team_id` |
| `games` | game | `game_id`, `season`, `game_type`, `week`, `game_date`, `home_team_id`, `away_team_id`, `home_score`, `away_score`, `neutral_site`, `home_rest`, `away_rest`, `home_qb_id`, `away_qb_id` |
| `team_game_stats` | team, game | `game_id`, `team_id`, stats from the source |
| `quarterbacks` | quarterback | `player_id`, `name` |
| `qb_games` | quarterback, game | `game_id`, `player_id`, `plays`, `epa` |

- Granularity: per game. Season figures are calculated from earlier games, never loaded as totals.
- Aliases: `STL` and `LAR` to `LA`, `SD` to `LAC`, `OAK` to `LV`

## Comparison rules

- Method: logistic regression on the difference between the two teams' stats and quarterbacks
- Stats compared: points, passing and rushing EPA (expected points added), turnovers, sacks and penalty yards; each for and against
- Quarterbacks: each starter's own EPA per play (passes, sacks and runs), whichever team he played for
  - Only his most recent 2,000 plays count, about three seasons
  - Everyone starts at -0.15, below average. That counts as 100 plays, so it fades as he plays
- Which quarterback: the one named by the user, else the scheduled starter, else the team's previous starter
- Normalisation: per-game averages
- Games counted: season to date
- Early season, when a team has few or no games: carry over last season. Its weight falls evenly from 100% before the first game to zero after 8 games
- First season loaded (1999): has no earlier season, so use it only as carry-over, not for training
- Home advantage: included, except at neutral sites
- Rest days: included, as the difference between the two teams
- Missing stats: averages skip them. If a team has no value at all, the stat is shown as missing and favours neither team
- Learning: only from seasons before the one being predicted or tested
- Ties: excluded from training and evaluation

## Evaluation

- Test seasons: 2023 to 2025, not used for training or for choosing stats
- Baseline: always pick the home team, 54.9% correct over those seasons (855 games, 1 tie excluded, neutral sites included)
- Pass: accuracy above the baseline on the test seasons
- Also report: Brier score, which measures how good the probabilities are

Result on 2026-12-28:

| Method | Accuracy | Brier score (lower is better) |
|---|---|---|
| Logistic regression, with quarterbacks | 65.5% | 0.2165 |
| Logistic regression, team stats only | 64.4% | 0.2190 |
| Always the home team | 54.9% | 0.2478 |

Evaluation uses the quarterback who actually started. Before a real game, a late change has to be given with `--home-qb` or `--away-qb`.

## Storage

- DuckDB + Parquet: simplest, no services to run
- Location: `data/` in the project, not committed
- Tests use a small sample of 1999 data in `tests/fixtures/`, which is committed with credit to nflverse

## Licensing

- This project: Apache-2.0 (see `LICENSE`)
- Dependencies (including indirect ones), tools, data and services: open source, or at least free with no payment or subscription
- Check the licence before adding anything, and record it here

Checked 2026-12-27:

| Item | Used for | Licence |
|---|---|---|
| Python | Language | PSF-2.0 |
| uv | Project management | MIT or Apache-2.0 |
| DuckDB | Storage | MIT |
| pytest | Tests | MIT |
| ruff | Lint and format | MIT |
| pytest-cov | Coverage | MIT |
| coverage | Coverage (used by pytest-cov) | Apache-2.0 |
| SonarQube Cloud | Code quality | Hosted commercial service, not open source; free for public repositories on the OSS plan |
| GitHub Copilot CLI | Updates documentation | Proprietary, not open source; included in the free Copilot plan, with a usage allowance |
| GitHub Actions | Runs the scan | Hosted service; standard runners are free for public repositories |
| nflverse data | Data source | CC-BY-4.0; requires credit |
| scikit-learn | Logistic regression | BSD-3-Clause |

## Engineering standards

### Design patterns

Use a pattern where code would otherwise pick behaviour with several `if` statements. Uses:

| Pattern | Where |
|---|---|
| Strategy | Prediction methods, so logistic regression and the home-team baseline are interchangeable; ways to give a game's time, by week or by date |
| Chain of Responsibility | Ingest checks: missing rows, blank teams, team mapping, zeros that mean "not recorded" |
| Command | CLI commands: `ingest`, `predict`, `evaluate` |

A single guard clause stays an `if`.

### Constants

- Used by one class: a constant on that class
- Used by several: `constants.py`. Python loads a module once, so it acts as the singleton

### Tests

Every public function in `services/` has a mocked unit test, and a live test where possible.

| Type | Runs | Uses |
|---|---|---|
| Mocked | Automatically: git pre-push hook, and GitHub Actions before the SonarQube scan | Mocks and saved fixtures, no network |
| Live | Ad hoc, by hand | The real nflverse files |

- Coverage: 85% or higher across the project, from mocked tests only. A lower result fails the run

### SonarQube

- Service: SonarQube Cloud, organization `willmorejg`, project key `willmorejg_football-stats-compare`
- Plan: OSS, free for public repositories, so the GitHub repository must stay public
- Runs from GitHub Actions on pushes to `main` and on pull requests
- Coverage comes from the `coverage.xml` report that pytest-cov writes
- Quality gate: the default "Sonar way", which requires 80% coverage on new code. `pytest` separately enforces 85% overall
- The access token is the GitHub repository secret `SONAR_TOKEN`; never commit it

### Documentation

- The `update-docs` skill maintains the documents in `docs/`, except this spec, which people maintain
- Documents: business requirements, architecture, sequence diagrams, database schema and support guide; others are added when there is something to put in them
- Runs in a git pre-commit hook on the staged changes, and as a full review from a manual GitHub workflow
- The workflow needs the repository secret `COPILOT_GITHUB_TOKEN`: a fine-grained token with only the "Copilot Requests" permission

## Milestones

1. Scaffold: uv project; pytest, ruff and the 85% coverage check passing; SonarQube scan working
2. Ingest one season from the source, then all seasons
3. Predict one game end to end from the CLI
4. Evaluate against the baseline on the test seasons

All four are done.

## Decisions

| Date | Decision | Why |
|---|---|---|
| 2026-12-26 | Sport is American football | Project owner's choice |
| 2026-12-27 | NFL only, single user | Project owner's choice |
| 2026-12-27 | v1 predicts pregame winners from team stats; players move to v2 | Keeps v1 small |
| 2026-12-27 | nflverse, 1999 onward | Free, no key, covers games and team stats |
| 2026-12-27 | Per-game data | Season totals would leak later results into predictions |
| 2026-12-27 | DuckDB + Parquet | Simplest, no services to run |
| 2026-12-27 | CLI | Smallest interface for a single user |
| 2026-12-27 | Python 3.14 | Installed locally; 3.10 is end of life; DuckDB supports it |
| 2026-12-27 | Read nflverse Parquet files directly, without `nflreadpy` | One less dependency |
| 2026-12-27 | Logistic regression | Simple, and gives a win probability |
| 2026-12-27 | Compare points, EPA, turnovers, sacks and penalties | Small set covering scoring, efficiency and mistakes |
| 2026-12-27 | Count the season to date | Reflects the current team |
| 2026-12-27 | Carry over last season for early games | Allows predictions from week 1 |
| 2026-12-27 | Include rest days | Already in the source data |
| 2026-12-27 | License the project under Apache-2.0 | Project owner's choice; MIT also acceptable |
| 2026-12-27 | Everything used is open source, or at least free of charge | Project owner's choice |
| 2026-12-27 | Design patterns instead of long `if` chains | Project owner's choice |
| 2026-12-27 | Constants live on the class, or in `constants.py` when shared | Project owner's choice |
| 2026-12-27 | Mocked tests automated, live tests ad hoc, 85% coverage minimum | Project owner's choice |
| 2026-12-27 | SonarQube Cloud, run from GitHub Actions | Project owner's choice; free for public repositories |
| 2026-12-27 | Mocked tests run in a git pre-push hook | Project owner's choice, for now |
| 2026-12-27 | Add scikit-learn | Provides logistic regression |
| 2026-12-27 | Use SonarQube's default quality gate (80% on new code) | Project owner's choice; `pytest` still enforces 85% overall |
| 2026-12-27 | Documentation maintained by a Copilot skill in a pre-commit hook | Project owner's choice |
| 2026-12-28 | Last season fades out over 8 games | Best of 1 to 16 when tested on 2010-2022: 64.8% correct, against 64.0% for 4 games. The test seasons were not used |
| 2026-12-28 | Learn only from seasons before the one predicted | Same rule for predictions and evaluation, so the measured accuracy applies to both |
| 2026-12-28 | Adjust for the starting quarterback | A team's past stats do not show that its quarterback changed. On 2010-2022, games with a new starter went from 64.1% to 65.6% correct |
| 2026-12-28 | Rate quarterbacks on 2,000 recent plays, starting from -0.15 over 100 plays | Among the best Brier scores of the settings tried on 2010-2022; all of them beat team stats alone |
