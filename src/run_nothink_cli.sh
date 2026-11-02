#!/bin/zsh
cd "$(dirname "$0")/.."
export DATASET=synthetic BACKEND=cli THINKING=off
echo "===== claude-sonnet-5 thinking-off via cli  $(date)"
python3 src/arms.py claude-sonnet-5 3 && python3 src/judge.py claude-sonnet-5-nothink && python3 src/score.py claude-sonnet-5-nothink | head -12 && python3 src/summary.py && python3 src/workbook.py
echo "===== ALL DONE $(date)"
