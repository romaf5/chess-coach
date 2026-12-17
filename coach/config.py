"""Paths and constants shared by the whole app."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
VENDOR = WEB / "vendor"

# COACH_DATA lets tests (or a second player) use a separate data folder.
DATA = Path(os.environ.get("COACH_DATA", ROOT / "data"))
SHARED = ROOT / "data"  # engine, puzzles, tablebases: rebuildable, never personal

ENGINE_DIR = SHARED / "engine"
PUZZLE_DB = SHARED / "puzzles.db"
OPENINGS_TSV = SHARED / "openings.tsv"
SYZYGY = SHARED / "syzygy"
COACH_DB = DATA / "coach.db"  # the one file worth backing up

USER_AGENT = "chess-coach-local/1.0"
