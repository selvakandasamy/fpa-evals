#!/bin/zsh
cd "$(dirname "$0")/.."
export DATASET=synthetic BACKEND=cli
echo "===== claude-opus-5 via cli  $(date)"
python3 src/arms.py claude-opus-5 3 && python3 src/judge.py claude-opus-5 && python3 src/score.py claude-opus-5 | head -12 && python3 src/summary.py && python3 src/workbook.py
echo "===== ALL DONE $(date)"
