# football-stats-compare

Compares NFL teams on per-game stats and starting quarterbacks to predict the winner of a game before it
is played, with a win probability. Single user.

Full spec: docs/spec.md. Read it before starting a new feature.
`TODO(...)` marks an undecided item. Ask about it; don't pick an answer silently.

## Stack

- Python 3.14, managed with uv (never call pip directly)
- Data source: nflverse, 1999 season onward
- Storage: DuckDB + Parquet
- Interface: CLI
- Licence: Apache-2.0
- Quality: pytest with pytest-cov, ruff, SonarQube Cloud

## Commands

- Install: `uv sync`
- Turn on the git hooks, once per clone: `git config core.hooksPath .githooks`
- Test (mocked, with coverage): `uv run pytest --cov`
- Live tests, ad hoc only: `uv run pytest -m live --no-cov`
- Lint and format: `uv run ruff check --fix && uv run ruff format`
- Run: `uv run football-stats-compare <command>` (`ingest`, `predict`,
  `evaluate`; examples are in docs/support.md)

## Layout

- `src/football_stats_compare/services/`: service layer; one service per feature, called by the CLI
- `src/football_stats_compare/ingest/`: fetch and load raw data
- `src/football_stats_compare/storage/`: read and write tables
- `src/football_stats_compare/compare/`: comparison and prediction logic, no I/O
- `src/football_stats_compare/constants.py`: constants shared by more than one class
- `src/football_stats_compare/models.py`, `errors.py`: data and errors shared by the layers
- `src/football_stats_compare/commands.py`: one class for each CLI command
- `src/football_stats_compare/cli.py`: command line entry point
- `tests/unit/`: mocked tests, with saved source responses in `tests/fixtures/`
- `tests/live/`: tests against the real source
- `.githooks/pre-commit`: updates `docs/` with the `update-docs` skill (skip once with `SKIP_DOCS=1`)
- `.githooks/pre-push`: lint and mocked tests before each push
- `.github/skills/update-docs/`: Copilot skill that creates and updates the documents in `docs/`
- `.github/workflows/docs.yml`: runs the same skill as a full review, started by hand
- `.github/workflows/build.yml`: the same checks, then the SonarQube scan
- `data/`: downloaded and generated data; never commit it

## Conventions

- Type hints on public functions
- Use a design pattern instead of a chain of `if`/`elif` that selects behaviour:
  Strategy for interchangeable algorithms, Command for actions, Chain of
  Responsibility for ordered checks. A single guard clause is fine as an `if`
- No hard-coded values in logic. Use a class constant when one class needs it,
  or `constants.py` when several do
- Every public service function has a mocked unit test, and a live test where possible
- Mocked tests use mocks or saved fixtures, never the network. Mark live tests
  with `@pytest.mark.live`; the default run skips them
- Coverage from mocked tests stays at 85% or higher
- Run mocked tests and lint before calling work finished

## Rules

- A prediction may only use data from games played before the one being predicted
- Join team stats to games using the team mapping in docs/spec.md; the source's
  abbreviations differ between the two
- Read credentials from the environment; never commit them
- Ask before adding a dependency, and state its licence. It must be open source, or
  at least free with no payment or subscription. Same for indirect dependencies,
  data and services. Record it in docs/spec.md
- Never edit or delete data outside of the current projects directory.
- When a decision changes, update docs/spec.md in the same change
