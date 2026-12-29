#!/usr/bin/env bash
# Usage: check-and-report.sh <issue title> <command...>
# Runs the command. If it fails, opens an issue with that title (or comments on the open one) and
# exits 1; if it passes, closes the open issue. Needs GH_TOKEN and GH_REPO.
set -uo pipefail
title=$1
shift
out=$(mktemp)
body=$(mktemp)
"$@" > "$out" 2>&1
status=$?
cat "$out"

set -e
run_url="${GITHUB_SERVER_URL:-}/${GITHUB_REPOSITORY:-}/actions/runs/${GITHUB_RUN_ID:-}"
# Open issue with exactly this title, if any (search is fuzzy, so filter exactly).
existing=$(gh issue list --state open --search "\"$title\" in:title" --limit 100 --json number,title \
  --jq "map(select(.title == \"$title\"))[0].number // empty")

if [ "$status" != 0 ]; then
  {
    echo "The weekly check failed (exit code $status). Run: $run_url"
    echo
    echo '```'
    tail -c 60000 "$out"
    echo '```'
  } > "$body"
  if [ -n "$existing" ]; then
    gh issue comment "$existing" --body-file "$body"
  else
    gh issue create --title "$title" --body-file "$body"
  fi
  exit 1
fi
if [ -n "$existing" ]; then
  gh issue close "$existing" --comment "The check passes again. Run: $run_url"
fi
