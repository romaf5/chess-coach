#!/usr/bin/env bash
# Starts Chess Coach. The first run installs everything it needs.
set -euo pipefail
cd "$(dirname "$0")"

find_python() {
  local p
  for p in python3 python3.14 python3.13 python3.12 python3.11 python3.10; do
    "$p" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2> /dev/null && { command -v "$p"; return; }
  done
  echo "Chess Coach needs Python 3.10 or newer." >&2
  if [ "$(uname)" = Darwin ]; then
    echo "Get it from https://www.python.org/downloads/ or with: brew install python" >&2
  else
    echo "On Ubuntu or Debian: sudo apt install python3 python3-venv" >&2
  fi
  return 1
}

# Installs the Python packages once, and again when requirements.txt changes.
if ! [ -x .venv/bin/python ] || ! cmp -s requirements.txt .venv/requirements.txt; then
  if ! .venv/bin/python -m pip --version > /dev/null 2>&1; then
    python="$(find_python)"
    "$python" -m venv --clear .venv
  fi
  .venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt
  cp requirements.txt .venv/requirements.txt
fi
[ -f data/puzzles.db ] && [ -x data/engine/stockfish ] || .venv/bin/python -m coach.setup_data
exec .venv/bin/python -m coach.app "$@"
