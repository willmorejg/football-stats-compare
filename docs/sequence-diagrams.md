# Sequence Diagrams

## CLI: Ingest

```mermaid
sequenceDiagram
    actor User
    participant CLI
    participant Service as IngestService
    participant Source as NflverseSource
    participant Checks as Ingest checks
    participant Database

    User->>CLI: ingest --seasons 1999-2026
    CLI->>Service: ingest(seasons)
    Service->>Source: refresh()
    Source->>Source: download teams and schedule
    Service->>Database: save teams and aliases
    loop Each season
        Service->>Source: games, team_stats, quarterbacks (season)
        Source-->>Service: games, stat rows and quarterbacks
        Service->>Checks: handle(batch)
        Checks-->>Service: corrected batch, issues
        Service->>Database: replace the season in one transaction
        Service-->>CLI: season report
        CLI-->>User: print games, stat rows and issues
    end
```

## CLI: Predict

```mermaid
sequenceDiagram
    actor User
    participant CLI
    participant Service as PredictionService
    participant Database
    participant History as MatchupComparer
    participant Strategy as PredictionStrategy

    User->>CLI: predict --home KC --away BUF --season 2026 --week 10
    CLI->>Service: predict(home, away, when, neutral)
    Service->>Database: teams, aliases, games, team games, quarterbacks
    Database-->>Service: rows
    Service->>Service: find the teams, the scheduled game and any named quarterback
    Service->>History: compare(matchup)
    Note over History: Only games before this one.<br/>Last season fades out over 8 games.<br/>Starters are rated on their own plays.
    History-->>Service: averages and starters for both teams
    Service->>Strategy: fit(games from earlier seasons)
    Service->>Strategy: home_win_probability(features)
    Strategy-->>Service: probability
    Service-->>CLI: prediction
    CLI-->>User: print winner, probability, starters and stats
```

## CLI: Evaluate

```mermaid
sequenceDiagram
    actor User
    participant CLI
    participant Service as EvaluationService
    participant Database
    participant History as MatchupComparer
    participant Strategy as PredictionStrategy

    User->>CLI: evaluate --seasons 2023-2025
    CLI->>Service: evaluate(2023, 2025)
    Service->>Database: games, team games, quarterback games
    Database-->>Service: rows
    loop Each game, without ties
        Service->>History: compare(matchup)
        History-->>Service: averages and starters before that game
    end
    loop Logistic regression, then the home-team baseline
        Service->>Strategy: fit(games before 2023)
        Service->>Strategy: home_win_probability(each game)
        Strategy-->>Service: probabilities
        Service->>Service: accuracy and Brier score
    end
    Service-->>CLI: evaluation
    CLI-->>User: print both scores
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
