#!/bin/sh
# Runs the update-docs skill with GitHub Copilot CLI.
# Usage: run.sh staged | full
set -eu

MAX_AI_CREDITS="${DOCS_MAX_AI_CREDITS:-50}"

case "${1:-}" in
  staged) task="Review the staged changes (git diff --cached)." ;;
  full) task="Do a full review of the documentation against the code." ;;
  *) echo "usage: $0 staged|full" >&2; exit 2 ;;
esac

root=$(git rev-parse --show-toplevel)
cd "$root"

# Copilot may write only inside docs/, and never to the spec.
copilot -p "Use the update-docs skill. $task" \
  --silent --no-color --no-ask-user --disable-builtin-mcps \
  --max-ai-credits "$MAX_AI_CREDITS" \
  --allow-tool="write($root/docs/**)" \
  --deny-tool="write($root/docs/spec.md)" \
  --deny-tool="shell(git commit)" \
  --deny-tool="shell(git push)" \
  --deny-tool="shell(git add)" \
  --deny-tool="url"
