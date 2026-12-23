#!/usr/bin/env bash
# Run headless Claude Code labelers with the skill installed as a project skill.
# Usage: run_labelers.sh EVAL_DIR REPS "name:model:effort" ...   (runs 1..REPS; set FIRST_REP to add runs, e.g. FIRST_REP=4 REPS=5)
# Each run gets its own folder with a fresh copy of the skill and input.jsonl, so runs are independent.
# --strict-mcp-config keeps the account's claude.ai connectors out of the runs.
set -u
CLAUDE="${CLAUDE_BIN:-claude}"   # set CLAUDE_BIN if claude is not on PATH
SKILL="${SKILL_DIR:-$(cd "$(dirname "$0")/../../ai-disclosure-classifier" && pwd)}"   # SKILL_DIR: test another copy of the skill
EVAL="$(cd "$1" && pwd)"; REPS="$2"; shift 2

PROMPT='input.jsonl holds sentence records from a 10-K filing that a keyword search flagged as mentioning AI (fields id, target, prev, next, subheading). Label every record. Reply with JSON Lines only: one JSON object per record, in input order, and no other text.'
if [ "$SKILL" = none ]; then   # SKILL_DIR=none: no skill installed; the prompt names only the classes and the output format
  PROMPT="$PROMPT"' Give each target sentence one of six classes: Current, Plan, Demand, Risk, Generic, NotAI. Label only the target sentence. Output format: {"id": "...", "label": "Current", "probs": {"Current": 0.9, "Plan": 0.0, "Demand": 0.0, "Risk": 0.0, "Generic": 0.1, "NotAI": 0.0}, "why": "at most 25 words"}'
fi

for cfg in "$@"; do
  IFS=: read -r name model effort <<<"$cfg"
  for r in $(seq "${FIRST_REP:-1}" "$REPS"); do
    d="$EVAL/runs/$name-r$r"
    rm -rf "$d"; mkdir -p "$d/.claude/skills"
    [ "$SKILL" = none ] || cp -r "$SKILL" "$d/.claude/skills/"
    cp "$EVAL/input.jsonl" "$d/"
    (
      cd "$d"
      start=$(date +%s)
      "$CLAUDE" -p "$PROMPT" --model "$model" --effort "$effort" \
        --setting-sources project --tools "Skill,Read" --no-session-persistence --strict-mcp-config \
        --output-format stream-json --verbose > stream.jsonl 2> stderr.txt
      echo "exit=$? seconds=$(( $(date +%s) - start ))" > done.txt
    ) &
  done
done
wait
for f in "$EVAL"/runs/*/done.txt; do echo "$(basename "$(dirname "$f")"): $(cat "$f")"; done
