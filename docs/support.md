# Support Guide

## Setup

### Install

```bash
# Clone the repository
git clone https://github.com/willmorejg/football-stats-compare.git
cd football-stats-compare

# Install dependencies with uv (never pip directly)
uv sync

# Turn on git hooks, once per clone
git config core.hooksPath .githooks
```

### Requirements

- Git
- Python 3.14 or later (uv installs it if missing)
- uv project manager (https://astral.sh/uv)
- DuckDB (installed as a dependency)
- scikit-learn (installed as a dependency)

## Running Commands

### Display help

```bash
uv run football-stats-compare --help
```

### Display version

```bash
uv run football-stats-compare --version
```

### Ingest

Load games and team stats from nflverse (1999 to current season):

```bash
# One season
uv run football-stats-compare ingest --seasons 2026

# Range of seasons
uv run football-stats-compare ingest --seasons 1999-2026
```

Downloads go to `data/raw/` and the database is `data/football.duckdb`. Use `--data-dir` with any command to keep them elsewhere. Loading a season again replaces it, so run this for the current season to pick up new results.

The report lists problems in the source. These are expected: `1999_01_BAL_STL`, `1999_09_PHI_CAR`, `2000_03_SD_KC` and `2000_06_BUF_MIA`. So are lines saying a listed starter did not play, mostly in 2024 and 2026.

### Predict

Compare two teams to predict the winner of an upcoming game:

```bash
uv run football-stats-compare predict --home KC --away BUF --season 2026 --week 10
```

Use a date instead of a week, or a neutral site:

```bash
uv run football-stats-compare predict --home KC --away BUF --date 2027-02-14 --neutral
```

Scheduled starting quarterbacks are used. If none is announced, the output says it assumed the team's previous starter. Name another one to replace him:

```bash
uv run football-stats-compare predict --home JAX --away WAS --season 2026 --week 17 --away-qb "Marcus Mariota"
```

Teams can be a current abbreviation, an old one such as `OAK`, or a full name in quotes.

Output: predicted winner, win probability, both starting quarterbacks with their ratings, and stats used for comparison.

### Evaluate

Run predictions over past games and measure accuracy:

```bash
uv run football-stats-compare evaluate --seasons 2023-2025
```

Output: accuracy next to the home-team baseline (54.9%), Brier score, and the number of games.

## Testing

### Run all tests (mocked, with coverage report)

```bash
uv run pytest --cov
```

Coverage must be 85% or higher. The report is printed to the terminal. Add `--cov-report=xml` to also write `coverage.xml`, as the build does.

### Run only specific tests

```bash
# Run one test file
uv run pytest tests/unit/test_cli.py

# Run one test function
uv run pytest tests/unit/test_cli.py::test_version_prints_the_installed_version

# Run only tests matching a pattern
uv run pytest -k "version"
```

### Run live tests (network required, ad hoc only)

Live tests fetch real data from nflverse. They are skipped by default and run only when explicitly requested:

```bash
uv run pytest -m live --no-cov
```

These tests are marked with `@pytest.mark.live` in the code.

## Linting and Formatting

```bash
# Check for lint issues
uv run ruff check

# Fix issues and format code
uv run ruff check --fix
uv run ruff format
```

Both are run automatically in the `pre-push` git hook before each push.

## Troubleshooting

### Errors from the commands

| Message | What to do |
|---|---|
| `no data has been loaded; run ingest first` | Run `ingest`, or check `--data-dir` |
| `no results loaded for: ...` or `no games loaded for season ...` | Ingest those seasons |
| `no earlier games for one of the teams ...` | Ingest that season and the one before it |
| `quarterbacks are missing for seasons ...` | The database is from an older version. Run `ingest --seasons 1999-2026` once |
| `0 quarterbacks are named ...` | Use the full name, such as `"Patrick Mahomes"`. A quarterback who has never played or been listed as a starter is not known |
| `not enough earlier games to learn from` | Ingest more seasons before the one you want; `1999-2026` loads them all |
| `could not download ...` | Check the connection and https://status.nflverse.com. The previous file is kept |
| `could not open the database` | Close other programs using `data/football.duckdb`. If it is damaged, delete it and ingest again |

### "pre-commit: Copilot CLI not found"

The documentation checker couldn't find the Copilot CLI. It is not required to commit, but documentation may not be checked.

**To fix**: Install Copilot CLI globally (requires Node.js):
```bash
npm install --global @github/copilot
```

Skip the check once if you can't install it:
```bash
SKIP_DOCS=1 git commit
```

### "pre-commit: Copilot failed"

Copilot started but did not finish. The commit continues unless `docs/` was already changed.

**To fix**:
- "No authentication information found": run `copilot` and enter `/login`
- Usage limit reached: wait for the allowance to renew, or raise the cap for one run with `DOCS_MAX_AI_CREDITS`

Then run a full review: `.github/skills/update-docs/scripts/run.sh full`

### Pre-push hook fails: lint or test errors

The `pre-push` hook runs `ruff check`, `ruff format --check`, and `pytest --cov` before allowing a push.

**To fix**:
1. Run the commands locally to see the errors:
   ```bash
   uv run ruff check --fix
   uv run ruff format
   uv run pytest --cov
   ```
2. Fix the issues and commit changes
3. Try `git push` again

### Pre-commit hook blocks commit: docs changed

If the `pre-commit` hook updates `docs/`, it stops the commit to let you review the changes.

**To proceed**:
1. Review the changes: `git status docs/` lists new files, `git diff docs/` shows edits
2. Stage them: `git add docs/`
3. Commit again: `git commit`

Or skip the check once:
```bash
SKIP_DOCS=1 git commit
```

### Test coverage below 85%

The mocked test suite must have 85% coverage.

**To check**: Run tests and look for the coverage report:
```bash
uv run pytest --cov
```

The report shows which lines are not covered. Add tests for the missing lines.

### SonarQube scan fails

The GitHub Actions workflow runs a SonarQube scan on pushes to `main` and all pull requests.

**To debug**:
1. Go to https://sonarcloud.io/organizations/willmorejg/projects
2. Click the **football-stats-compare** project
3. Look at the **Quality Gate** status and drill into individual issues
4. If the scan step itself failed, open the run in the repository's **Actions** tab. Check that Automatic Analysis is off in SonarQube and that the `SONAR_TOKEN` secret is valid

## Where to Look

| Issue | File |
|---|---|
| General setup, commands, conventions | [CLAUDE.md](../CLAUDE.md) |
| Project spec, requirements, tech stack, data model | [docs/spec.md](spec.md) |
| Component responsibilities, design patterns | [docs/architecture.md](architecture.md) |
| Database tables and columns | [docs/database-schema.md](database-schema.md) |
| Sequence of a CLI command or automated process | [docs/sequence-diagrams.md](sequence-diagrams.md) |
| Test configuration, coverage requirements | [pyproject.toml](../pyproject.toml) (`[tool.pytest]` and `[tool.coverage]` sections) |
| Git hooks (pre-commit, pre-push) | [.githooks](../.githooks) |
| GitHub Actions workflows | [.github/workflows](../.github/workflows) |
| Linting and formatting rules | [pyproject.toml](../pyproject.toml) (`[tool.ruff]` section) |
| CLI entry point and argument parsing | [src/football_stats_compare/cli.py](../src/football_stats_compare/cli.py) |
| Unit tests | [tests/unit/](../tests/unit/) |

## Credentials

The application needs no credentials. The GitHub workflows use these two; never commit them.

### COPILOT_GITHUB_TOKEN

Fine-grained GitHub token with only the "Copilot Requests" permission. Used by the `docs.yml` workflow to run the `update-docs` skill.

Store as a GitHub repository secret; the workflow loads it from `${{ secrets.COPILOT_GITHUB_TOKEN }}`.

### SONAR_TOKEN

SonarQube API token for the `willmorejg/football-stats-compare` project.

Store as a GitHub repository secret; the workflow loads it from `${{ secrets.SONAR_TOKEN }}`.

## Development Workflow

1. **Create a branch** for your feature:
   ```bash
   git checkout -b feature/my-feature
   ```

2. **Make changes** to the code

3. **Commit changes**:
   ```bash
   git add .
   git commit -m "Description of changes"
   ```
   The `pre-commit` hook updates documentation; review and re-commit if it changed.

4. **Push changes**:
   ```bash
   git push origin feature/my-feature
   ```
   The `pre-push` hook runs lint and tests; fix any failures before pushing.

5. **Create a pull request** on GitHub

6. **GitHub Actions** runs lint, tests, and SonarQube scan on the PR

7. **Review and merge** when checks pass

## References

- [nflverse](https://github.com/nflverse/nflverse-data): NFL stats data source
- [DuckDB](https://duckdb.org): SQL database
- [scikit-learn](https://scikit-learn.org): Machine learning, used for logistic regression
- [pytest](https://pytest.org): Testing framework
- [ruff](https://docs.astral.sh/ruff/): Linting and formatting
- [SonarQube](https://www.sonarsource.com/products/sonarqube/): Code quality scanner
