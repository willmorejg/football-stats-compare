# Business Requirements

## Goal

Ingest NFL stats and compare two teams to predict the outcome of a game before it is played, with a win probability.

## Users

Single user, running from the command line.

## Scope (v1)

- Sport: American football
- Level: NFL
- Games: regular season and playoffs
- Seasons covered: 1999 to current
- Comparison basis: team vs team, using per-game team stats and the starting quarterbacks
- Result: predicted winner and win probability

Out of scope for v1:
- Live scores and in-game predictions
- Players other than the starting quarterbacks
- Predicted points for each team (candidate for v2)
- Injuries and weather

## Requirements

### BR-1: Ingest team stats from the data source

The system loads games and team stats from nflverse into storage.

- Loads one season, or a range of seasons, with one command
- Re-running a load creates no duplicates
- Reports rows that are missing or malformed
- Every team stat row joins to a game, or is reported

Status: Done

### BR-2: Predict the winner of a game

The system compares two teams' stats and predicts the winner.

- Input: home team, away team, and the date or week; option for a neutral site
- Output: predicted winner, win probability, and the stats compared
- Uses only games played before the one being predicted
- The stats shown match a hand-checked example
- Unknown team names give a clear error
- Missing stats show as missing, not as zero

Status: Done

### BR-3: Evaluate prediction accuracy

The system runs the prediction over past games and reports how well it performed.

- Reports accuracy and Brier score next to the baseline (always picking home team, 54.9% over 2023–2025)
- Reports the number of games, ties excluded
- Uses games from 2023–2025 for testing, with no games from those seasons in training

Status: Done

### BR-4: Account for the starting quarterback

The prediction reflects who starts at quarterback, not just how the team has done.

- A quarterback's rating follows him to a new team
- The scheduled starter is used, or the team's previous starter if none is listed
- The user can name a different starter for either team
- The output names both starters, and says when one is assumed

Status: Done

## Constraints

- Everything used is open source, or at least free with no payment or subscription
- nflverse data is CC-BY-4.0: credit nflverse if results are published
- The GitHub repository stays public, which the free SonarQube Cloud plan requires

## Success Criteria

The prediction accuracy exceeds the baseline (always picking the home team, 54.9% over 2023–2025 games).

Status: Met. The model is correct in 65.5% of those games; see [Evaluation](spec.md#evaluation).
