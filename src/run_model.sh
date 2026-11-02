#!/bin/zsh
# Run one model through the full pipeline: arms -> tone judge -> scores.
# Usage: src/run_model.sh <model> [repeats]
# Env:   DATASET (default synthetic) · BACKEND (claude-* only: api|cli) · THINKING=off (claude cli) · EFFORT (gpt-* via Codex)
#        JUDGE_BACKEND (default cli: the Haiku tone judge via Claude Code headless; set api when the Anthropic key has credit)
cd "$(dirname "$0")/.."
M=$1; R=${2:-3}
export DATASET=${DATASET:-synthetic}
TAG=$M; [[ "$THINKING" == "off" ]] && TAG="$TAG-nothink"; [[ -n "$EFFORT" ]] && TAG="$TAG-$EFFORT"
echo "===== $M  (tag $TAG)  $(date)"
python3 src/arms.py "$M" "$R" && BACKEND=${JUDGE_BACKEND:-cli} python3 src/judge.py "$TAG" && python3 src/score.py "$TAG" | head -14
echo "===== DONE $TAG  $(date)"
