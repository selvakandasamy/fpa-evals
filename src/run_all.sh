#!/bin/zsh
# Runs the full pipeline on the synthetic dataset for each model, sequentially.
cd "$(dirname "$0")/.."
export DATASET=synthetic
for M in claude-sonnet-5 claude-haiku-4-5-20251001 claude-opus-5; do
  echo "===== $M  $(date)"
  python3 src/arms.py $M 3 && python3 src/judge.py $M && python3 src/score.py $M | head -12
done
echo "===== ALL DONE $(date)"
