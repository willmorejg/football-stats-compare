# Database Schema

The tables are in `data/football.duckdb`. `storage/database.py` creates them.

Foreign keys below show how the tables join. The database does not enforce them; the ingest checks drop and report rows that do not match.

## ER Diagram

```mermaid
erDiagram
    TEAMS ||--o{ TEAM_ALIASES : has
    TEAMS ||--o{ GAMES : "plays in (home)"
    TEAMS ||--o{ GAMES : "plays in (away)"
    GAMES ||--o{ TEAM_GAME_STATS : "has stats for"
    TEAMS ||--o{ TEAM_GAME_STATS : "stats for"
    QUARTERBACKS ||--o{ GAMES : starts
    QUARTERBACKS ||--o{ QB_GAMES : "played in"
    GAMES ||--o{ QB_GAMES : "has plays for"

    TEAMS {
        string team_id PK "current team abbreviation, e.g., KC, BUF, LA"
        string name "franchise name, e.g., Kansas City Chiefs"
    }

    TEAM_ALIASES {
        string alias PK "historical abbreviation, e.g., STL, SD, OAK"
        string team_id FK "current team_id"
    }

    GAMES {
        string game_id PK "unique game identifier"
        int season "NFL season"
        string game_type "REG, WC, DIV, CON or SB"
        int week "week number"
        date game_date "game date"
        string home_team_id FK "current home team abbreviation"
        string away_team_id FK "current away team abbreviation"
        int home_score "final home score"
        int away_score "final away score"
        bool neutral_site "true if game at neutral site"
        int home_rest "rest days for home team"
        int away_rest "rest days for away team"
        string home_qb_id FK "home starting quarterback"
        string away_qb_id FK "away starting quarterback"
    }

    QUARTERBACKS {
        string player_id PK "nflverse player ID"
        string name "full name"
    }

    QB_GAMES {
        string game_id PK, FK "unique game identifier"
        string player_id PK, FK "quarterback"
        int plays "passes, sacks and runs"
        float epa "EPA on those plays"
    }

    TEAM_GAME_STATS {
        string game_id PK, FK "unique game identifier"
        string team_id PK, FK "current team abbreviation"
        float passing_epa "EPA on passing plays"
        float rushing_epa "EPA on rushing plays"
        int turnovers "interceptions thrown plus fumbles lost"
        int sacks_suffered "sacks allowed"
        int penalty_yards "penalty yards committed"
    }
```

## Tables

### `teams`

Franchise names and current abbreviations.

| Column | Type | Key | Description |
|---|---|---|---|
| `team_id` | string | PK | Current team abbreviation (e.g., `KC`, `BUF`, `LA`) |
| `name` | string | | Franchise name (e.g., `Kansas City Chiefs`) |

**Source**: nflverse `teams` release for names; `schedules` has abbreviations only  
**Notes**: Current abbreviations. Historical names and locations are not stored; only the current identity.

### `team_aliases`

Historical team abbreviations, mapped to current identities.

| Column | Type | Key | Description |
|---|---|---|---|
| `alias` | string | PK | Historical abbreviation (e.g., `STL`, `SD`, `OAK`) |
| `team_id` | string | FK to `teams.team_id` | Current team abbreviation |

**Source**: nflverse data issues documented in [spec.md#data-source](spec.md#data-source)  
**Examples**: `STL` → `LA`, `SD` → `LAC`, `OAK` → `LV`  
**Notes**: `LAR` is also included, another abbreviation for the Rams. Ingest applies these before storing, so every table uses current abbreviations. `predict` uses them to accept old names.

### `games`

One row per game: schedule, scores, rest and site information.

| Column | Type | Key | Description |
|---|---|---|---|
| `game_id` | string | PK | Unique game identifier from nflverse |
| `season` | int | | NFL season (e.g., 2026) |
| `game_type` | string | | `REG`, or a playoff round: `WC`, `DIV`, `CON`, `SB` |
| `week` | int | | Week number. Playoffs continue the count: weeks 18–21 when the regular season has 17 weeks, 19–22 when it has 18 |
| `game_date` | date | | Game date |
| `home_team_id` | string | FK to `teams.team_id` | Home team (current abbreviation) |
| `away_team_id` | string | FK to `teams.team_id` | Away team (current abbreviation) |
| `home_score` | int | | Final home score (after the game is played) |
| `away_score` | int | | Final away score (after the game is played) |
| `neutral_site` | bool | | `true` if game at neutral site |
| `home_rest` | int | | Rest days for home team (days since previous game) |
| `away_rest` | int | | Rest days for away team (days since previous game) |
| `home_qb_id` | string | FK to `quarterbacks.player_id` | Home starter. NULL if not announced, or if the listed starter did not play |
| `away_qb_id` | string | FK to `quarterbacks.player_id` | Away starter, as above |

**Source**: nflverse `schedules` dataset  
**Notes**: Scores are populated only after the game is played. For prediction, ignore post-game rows or filter by game date.

### `team_game_stats`

One row per team per game: offensive and defensive statistics.

| Column | Type | Key | Description |
|---|---|---|---|
| `game_id` | string | PK, FK to `games.game_id` | Game identifier |
| `team_id` | string | PK, FK to `teams.team_id` | Team (current abbreviation) |
| `passing_epa` | float | | Expected points added on passing plays |
| `rushing_epa` | float | | Expected points added on rushing plays |
| `turnovers` | int | | Source columns `passing_interceptions` plus `fumbles_lost_total` |
| `sacks_suffered` | int | | Sacks allowed |
| `penalty_yards` | int | | Penalty yards committed |

**Source**: nflverse `stats_team_week_<season>` datasets  
**Notes**:
- A missing value is stored as NULL. If at least 95% of a season's rows are zero for a stat, the zeros are treated as "not recorded" and stored as NULL.
- Points come from `games`.
- Stats "against" a team come from the opponent's row for the same `game_id`, so they are not stored twice.
- Three games have no rows here, and ingest reports them. See [Data source](spec.md#data-source).

### `quarterbacks`

Everyone who played or was listed as a starter at quarterback.

| Column | Type | Key | Description |
|---|---|---|---|
| `player_id` | string | PK | nflverse player ID |
| `name` | string | | Full name |

**Source**: nflverse `stats_player_week_<season>`. The schedule's name is used only for a starter who has no plays that season, because some of its names are wrong.

### `qb_games`

One row per quarterback per game in which he passed, was sacked or ran.

| Column | Type | Key | Description |
|---|---|---|---|
| `game_id` | string | PK, FK to `games.game_id` | Game identifier |
| `player_id` | string | PK, FK to `quarterbacks.player_id` | Quarterback |
| `plays` | int | | Source columns `attempts`, `sacks_suffered` and `carries` added together |
| `epa` | float | | Source columns `passing_epa` and `rushing_epa` added together. NULL if a value is missing |

**Source**: nflverse `stats_player_week_<season>` datasets

## Changes to older databases

Opening a database made before quarterbacks were added creates the new columns and tables. They stay empty until those seasons are ingested again, and `predict` and `evaluate` ask for that.
