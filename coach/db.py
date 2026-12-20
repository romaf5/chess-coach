"""Personal progress storage (one SQLite file: data/coach.db)."""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from typing import Any, Iterator

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ratings(ts REAL NOT NULL, kind TEXT NOT NULL, rating REAL NOT NULL);
CREATE TABLE IF NOT EXISTS attempts(
    id INTEGER PRIMARY KEY, ts REAL NOT NULL, mode TEXT NOT NULL, pid INTEGER NOT NULL,
    rating INTEGER NOT NULL, themes TEXT NOT NULL, solved INTEGER NOT NULL,
    ms INTEGER NOT NULL, mine REAL NOT NULL);
CREATE INDEX IF NOT EXISTS attempts_pid ON attempts(pid);
CREATE TABLE IF NOT EXISTS cards(
    kind TEXT NOT NULL, ref TEXT NOT NULL, due REAL NOT NULL, step INTEGER NOT NULL,
    lapses INTEGER NOT NULL, PRIMARY KEY(kind, ref));
CREATE TABLE IF NOT EXISTS activity(
    id INTEGER PRIMARY KEY, ts REAL NOT NULL, day TEXT NOT NULL, kind TEXT NOT NULL, ok INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS activity_day ON activity(day);
CREATE TABLE IF NOT EXISTS runs(
    id INTEGER PRIMARY KEY, ts REAL NOT NULL, mode TEXT NOT NULL, score INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS done(
    kind TEXT NOT NULL, ref TEXT NOT NULL, times INTEGER NOT NULL, ts REAL NOT NULL,
    PRIMARY KEY(kind, ref));
CREATE TABLE IF NOT EXISTS games(
    id INTEGER PRIMARY KEY, source TEXT NOT NULL, source_id TEXT UNIQUE NOT NULL, pgn TEXT NOT NULL,
    white TEXT NOT NULL, black TEXT NOT NULL, color TEXT NOT NULL, result TEXT NOT NULL,
    outcome TEXT NOT NULL, my_rating INTEGER, opp_rating INTEGER, speed TEXT NOT NULL,
    played REAL NOT NULL, opening TEXT NOT NULL, accuracy REAL, review TEXT);
CREATE TABLE IF NOT EXISTS mistakes(
    id INTEGER PRIMARY KEY, game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    ply INTEGER NOT NULL, fen TEXT NOT NULL, played TEXT NOT NULL, best TEXT NOT NULL,
    accept TEXT NOT NULL, category TEXT NOT NULL, phase TEXT NOT NULL, loss REAL NOT NULL,
    text TEXT NOT NULL, seconds REAL);
CREATE TABLE IF NOT EXISTS plans(key TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sets(
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, created REAL NOT NULL, pids TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS set_cycles(
    id INTEGER PRIMARY KEY, set_id INTEGER NOT NULL REFERENCES sets(id) ON DELETE CASCADE,
    started REAL NOT NULL, finished REAL, pos INTEGER NOT NULL, correct INTEGER NOT NULL, ms INTEGER NOT NULL);
"""

DEFAULTS: dict[str, Any] = {
    "level": 900,  # self-reported chess.com rating
    "minutes": 30,  # daily training budget
    "chesscom": "",
    "lichess": "",
    "sound": True,
    "theme": "auto",
    "festive": "auto",  # the winter look: auto (December and early January), on or off
    "configured": False,  # has the player answered the first-run questions?
}

# Days until the next review after each success in a row. A miss goes back to 10 minutes.
INTERVALS = [1, 3, 7, 16, 35, 90, 180]


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    db = sqlite3.connect(config.COACH_DB, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def init() -> None:
    config.DATA.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)


def today() -> str:
    return date.today().isoformat()


def settings() -> dict[str, Any]:
    with connect() as db:
        saved = {r["key"]: json.loads(r["value"]) for r in db.execute("SELECT * FROM settings")}
    return {**DEFAULTS, **saved}


def save_settings(values: dict[str, Any]) -> dict[str, Any]:
    with connect() as db:
        for k, v in values.items():
            if k in DEFAULTS:
                db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, json.dumps(v)))
    return settings()


def rating(kind: str = "puzzle") -> float:
    with connect() as db:
        row = db.execute(
            "SELECT rating FROM ratings WHERE kind=? ORDER BY ts DESC, rowid DESC LIMIT 1", (kind,)
        ).fetchone()
    return row["rating"] if row else float(settings()["level"])


def log(kind: str, ok: bool = True) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO activity(ts, day, kind, ok) VALUES(?,?,?,?)",
            (time.time(), today(), kind, int(ok)),
        )


def mark_done(kind: str, ref: str) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO done VALUES(?,?,1,?) ON CONFLICT(kind, ref) "
            "DO UPDATE SET times=times+1, ts=excluded.ts",
            (kind, ref, time.time()),
        )


def done(kind: str) -> dict[str, int]:
    with connect() as db:
        return {r["ref"]: r["times"] for r in db.execute("SELECT * FROM done WHERE kind=?", (kind,))}


def schedule(kind: str, ref: str, ok: bool) -> float:
    """Spaced repetition: grow the gap on success, restart on failure. Returns the due time."""
    now = time.time()
    with connect() as db:
        row = db.execute("SELECT * FROM cards WHERE kind=? AND ref=?", (kind, ref)).fetchone()
        step, lapses = (row["step"], row["lapses"]) if row else (0, 0)
        if ok:
            due = now + INTERVALS[min(step, len(INTERVALS) - 1)] * 86400
            step += 1
        else:
            due, step, lapses = now + 600, 0, lapses + 1
        db.execute("INSERT OR REPLACE INTO cards VALUES(?,?,?,?,?)", (kind, ref, due, step, lapses))
    return due


def due_cards(kind: str) -> list[str]:
    with connect() as db:
        return [
            r["ref"]
            for r in db.execute(
                "SELECT ref FROM cards WHERE kind=? AND due<=? ORDER BY due", (kind, time.time())
            )
        ]


def card_steps(kind: str) -> dict[str, int]:
    with connect() as db:
        return {r["ref"]: r["step"] for r in db.execute("SELECT * FROM cards WHERE kind=?", (kind,))}


def day_streak() -> int:
    """Days in a row with any training. Today not trained yet does not break it."""
    with connect() as db:
        days = {r["day"] for r in db.execute("SELECT DISTINCT day FROM activity")}
    d = date.today()
    if d.isoformat() not in days:
        d -= timedelta(days=1)
    n = 0
    while d.isoformat() in days:
        n += 1
        d -= timedelta(days=1)
    return n


def add_run(mode: str, score: int) -> dict[str, Any]:
    with connect() as db:
        best = db.execute("SELECT MAX(score) b FROM runs WHERE mode=?", (mode,)).fetchone()["b"]
        db.execute("INSERT INTO runs(ts, mode, score) VALUES(?,?,?)", (time.time(), mode, score))
    return {"best": max(best or 0, score), "record": best is None or score > best}


def bests() -> dict[str, int]:
    with connect() as db:
        return {r["mode"]: r["b"] for r in db.execute("SELECT mode, MAX(score) b FROM runs GROUP BY mode")}


def when(ts: float) -> str:
    return datetime.fromtimestamp(ts).date().isoformat()
