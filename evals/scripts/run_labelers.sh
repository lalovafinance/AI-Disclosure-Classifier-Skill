#!/usr/bin/env bash
# Run headless Claude Code labelers with the skill installed as a project skill.
# Usage: run_labelers.sh EVAL_DIR REPS "name:model:effort" ...
# Each run gets its own folder with a fresh copy of the skill and input.jsonl, so runs are independent.
set -u
CLAUDE="${CLAUDE_BIN:-claude}"   # set CLAUDE_BIN if claude is not on PATH
SKILL="$(cd "$(dirname "$0")/../../ai-disclosure-classifier" && pwd)"
EVAL="$(cd "$1" && pwd)"; REPS="$2"; shift 2

PROMPT='input.jsonl holds sentence records from a 10-K filing that a keyword search flagged as mentioning AI (fields id, target, prev, next, subheading). Label every record. Reply with JSON Lines only: one JSON object per record, in input order, and no other text.'

for cfg in "$@"; do
  IFS=: read -r name model effort <<<"$cfg"
  for r in $(seq 1 "$REPS"); do
    d="$EVAL/runs/$name-r$r"
    rm -rf "$d"; mkdir -p "$d/.claude/skills"
    cp -r "$SKILL" "$d/.claude/skills/"
    cp "$EVAL/input.jsonl" "$d/"
    (
      cd "$d"
      start=$(date +%s)
      "$CLAUDE" -p "$PROMPT" --model "$model" --effort "$effort" \
        --setting-sources project --tools "Skill,Read" --no-session-persistence \
        --output-format stream-json --verbose > stream.jsonl 2> stderr.txt
      echo "exit=$? seconds=$(( $(date +%s) - start ))" > done.txt
    ) &
  done
done
wait
for f in "$EVAL"/runs/*/done.txt; do echo "$(basename "$(dirname "$f")"): $(cat "$f")"; done
