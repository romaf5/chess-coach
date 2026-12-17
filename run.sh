#!/usr/bin/env bash
# Starts Chess Coach. The first run installs everything it needs.
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi
[ -f data/puzzles.db ] && [ -d data/engine ] || .venv/bin/python -m coach.setup_data
exec .venv/bin/python -m coach.app "$@"
