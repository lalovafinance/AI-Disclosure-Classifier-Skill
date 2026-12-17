#!/usr/bin/env bash
# Blinded adjudication by a headless Claude Code session with the skill installed (question mode).
# Usage: run_judge.sh EVAL_DIR MODEL EFFORT   (expects EVAL_DIR/judge/candidates.jsonl from analyze.py judge-input)
set -u
CLAUDE="${CLAUDE_BIN:-claude}"   # set CLAUDE_BIN if claude is not on PATH
SKILL="${SKILL_DIR:-$(cd "$(dirname "$0")/../../ai-disclosure-classifier" && pwd)}"   # SKILL_DIR: judge with another copy of the skill
J="$(cd "$1" && pwd)/judge"; MODEL="$2"; EFFORT="$3"
rm -rf "$J/.claude"; mkdir -p "$J/.claude/skills"; cp -r "$SKILL" "$J/.claude/skills/"

PROMPT='candidates.jsonl holds AI sentence records from a 10-K (id, target, prev, next, subheading). Each record also has two candidate labels, label_A and label_B, from two different labelers. For every record, adjudicate the label the way the AI disclosure classifier skill does for a person asking how a sentence should be labeled or why two labels disagree: settle owner, timing, kind, label and concrete yourself under the rules, and say which candidate follows them. Reply with JSON Lines only, one object per record in input order and no other text, with the fields: id, owner, timing, kind, label, concrete, probs, why (the skill output fields), verdict ("A", "B", "both" or "neither"), explanation (at most 60 words naming the deciding rule, hard case or example number, and the step where a wrong candidate went wrong), and rule_gap (null, or one proposed sentence for Step 3 or one Hard cases row when no rule decides the case or two rules conflict).'

cd "$J"
start=$(date +%s)
"$CLAUDE" -p "$PROMPT" --model "$MODEL" --effort "$EFFORT" \
  --setting-sources project --tools "Skill,Read" --no-session-persistence --strict-mcp-config \
  --output-format stream-json --verbose > stream.jsonl 2> stderr.txt
echo "exit=$? seconds=$(( $(date +%s) - start ))" | tee done.txt
