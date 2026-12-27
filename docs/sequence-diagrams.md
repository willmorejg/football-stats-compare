# Sequence Diagrams

The three CLI commands are **Planned**; none exists in the code yet. The automated processes at the end exist today.

## CLI: Ingest (Planned)

Loads one or more seasons of games and team stats from nflverse into storage.

```mermaid
sequenceDiagram
    actor User
    participant CLI
    participant Ingest Service
    participant Storage
    participant nflverse
    
    User->>CLI: ingest --seasons 1999-2026
    CLI->>Ingest Service: ingest(seasons)
    
    Ingest Service->>nflverse: fetch schedules (1999-2026)
    nflverse-->>Ingest Service: schedules.parquet
    
    Ingest Service->>nflverse: fetch stats_team_week (1999-2026)
    nflverse-->>Ingest Service: stats_team_week_*.parquet
    
    Note over Ingest Service: Check for issues:<br/>- Team abbreviations differ<br/>- Handle historical aliases<br/>- Detect zeros that mean "not recorded"<br/>- Report missing/malformed rows
    
    Ingest Service->>Storage: insert games, teams, team_aliases, team_game_stats
    Storage-->>Ingest Service: rows inserted
    
    Ingest Service-->>CLI: summary (rows inserted, issues)
    CLI-->>User: print report
```

## CLI: Predict (Planned)

Compares two teams to predict the winner of an upcoming game.

```mermaid
sequenceDiagram
    actor User
    participant CLI
    participant Comparison Service
    participant Storage
    participant Prediction Model
    
    User->>CLI: predict --home KC --away BUF --season 2026 --week 10
    CLI->>Comparison Service: predict(home, away, season, week)
    
    Comparison Service->>Storage: get home team stats (season to date before week 10)
    Storage-->>Comparison Service: stats
    
    Comparison Service->>Storage: get away team stats (season to date before week 10)
    Storage-->>Comparison Service: stats
    
    Note over Comparison Service: Normalise stats to per-game averages<br/>Calculate stat differences<br/>Include rest days and home advantage<br/>Early season: carry over last season
    
    Comparison Service->>Prediction Model: predict(stat_differences)
    Prediction Model-->>Comparison Service: winner, win_probability
    
    Comparison Service-->>CLI: prediction result
    CLI-->>User: print predicted winner and probability
```

## CLI: Evaluate (Planned)

Runs predictions over past games and measures accuracy against the baseline.

```mermaid
sequenceDiagram
    actor User
    participant CLI
    participant Evaluation Service
    participant Storage
    participant Prediction Model
    
    User->>CLI: evaluate --seasons 2023-2025
    CLI->>Evaluation Service: evaluate(seasons)
    
    Evaluation Service->>Storage: get all games from 2023-2025
    Storage-->>Evaluation Service: games (855, 1 tie excluded)
    
    loop for each game
        Evaluation Service->>Storage: get team stats before this game
        Storage-->>Evaluation Service: stats
        
        Evaluation Service->>Prediction Model: predict(stat_differences)
        Prediction Model-->>Evaluation Service: predicted winner, win probability
        
        Note over Evaluation Service: Compare prediction to actual outcome
    end
    
    Note over Evaluation Service: Calculate:<br/>- Accuracy<br/>- Home-team baseline (54.9%)<br/>- Brier score
    
    Evaluation Service-->>CLI: metrics
    CLI-->>User: print accuracy, Brier score, game count
```

## Automated: Pre-commit Hook

Updates the documents when a commit changes code or configuration.

```mermaid
sequenceDiagram
    actor Developer
    participant Git
    participant Hook as pre-commit hook
    participant Copilot as Copilot CLI
    participant Docs as docs/

    Developer->>Git: git commit
    Git->>Hook: run
    alt SKIP_DOCS set, nothing relevant staged, already reviewed, or Copilot not installed
        Hook-->>Git: allow commit
    else Review needed
        Hook->>Copilot: update-docs skill, staged changes
        Copilot->>Docs: update if needed
        Copilot-->>Hook: result
        alt docs/ changed
            Hook-->>Developer: stop commit, ask for review
        else docs/ unchanged
            Hook-->>Git: allow commit, with a warning if Copilot failed
        end
    end
```

## Automated: Pre-push Hook and Build

```mermaid
sequenceDiagram
    actor Developer
    participant Hook as pre-push hook
    participant GitHub as GitHub Actions
    participant Sonar as SonarQube Cloud

    Developer->>Hook: git push
    Hook->>Hook: lint and mocked tests
    alt A check fails
        Hook-->>Developer: block push
    else All pass
        Hook->>GitHub: push continues
        Note over GitHub: Runs on pushes to main and on pull requests
        GitHub->>GitHub: install, lint, mocked tests with coverage
        GitHub->>Sonar: scan with coverage.xml
        Sonar-->>GitHub: quality gate result
        GitHub-->>Developer: build passes or fails
    end
```

## Automated: Update Docs Workflow

```mermaid
sequenceDiagram
    actor Developer
    participant GitHub as GitHub Actions
    participant Copilot as Copilot CLI
    participant Branch as docs/update branch

    Developer->>GitHub: start "Update docs" by hand
    GitHub->>Copilot: update-docs skill, full review
    Copilot-->>GitHub: updated documents
    alt docs/ changed
        GitHub->>Branch: commit and push
        GitHub-->>Developer: link to open a pull request
    else No changes
        GitHub-->>Developer: documentation is up to date
    end
```
