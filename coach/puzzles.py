"""Puzzle selection, rating and per-theme statistics."""

from __future__ import annotations

import hashlib
import json
import random
import sqlite3
import time
from contextlib import contextmanager
from functools import lru_cache
from typing import Any, Iterator

import chess

from . import config, db
from .explain import THEMES, describe

# Themes a player at this level should meet most often, in teaching order.
CORE = ["mateIn1", "hangingPiece", "fork", "mateIn2", "pin", "skewer", "discoveredAttack",
        "backRankMate", "capturingDefender", "trappedPiece", "defensiveMove", "advancedPawn"]


@contextmanager
def bank() -> Iterator[sqlite3.Connection]:
    con = sqlite3.connect(f"file:{config.PUZZLE_DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        yield con
    finally:
        con.close()


def to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "fen": row["fen"],
        "moves": row["moves"].split(),
        "rating": row["rating"],
        "themes": [{"id": t, "name": THEMES[t][0]} for t in row["themes"].split() if t in THEMES],
        "url": row["url"],
    }


def get(pid: int) -> dict[str, Any] | None:
    with bank() as con:
        row = con.execute("SELECT * FROM puzzles WHERE id=?", (pid,)).fetchone()
    return to_dict(row) if row else None


def seen(days: float = 60) -> set[int]:
    with db.connect() as con:
        return {
            r["pid"]
            for r in con.execute("SELECT DISTINCT pid FROM attempts WHERE ts>?", (time.time() - days * 86400,))
        }


def pick(low: float, high: float, theme: str | None = None, skip: set[int] = frozenset(), n: int = 1) -> list[dict[str, Any]]:
    """`n` random puzzles in a rating range, widening the range if there are not enough."""
    for _ in range(8):
        with bank() as con:
            if theme:
                rows = con.execute(
                    "SELECT pid FROM puzzle_themes WHERE theme=? AND rating BETWEEN ? AND ?", (theme, low, high)
                ).fetchall()
            else:
                rows = con.execute(
                    "SELECT id AS pid FROM puzzles WHERE rating BETWEEN ? AND ? ORDER BY random() LIMIT ?",
                    (low, high, n * 4 + 40),
                ).fetchall()
            ids = [r["pid"] for r in rows if r["pid"] not in skip]
            if len(ids) >= n:
                chosen = random.sample(ids, n)
                marks = ",".join("?" * n)
                found = con.execute(f"SELECT * FROM puzzles WHERE id IN ({marks})", chosen).fetchall()
                return [to_dict(r) for r in found]
        low, high = low - 100, high + 100
    return []


def next_rated(theme: str | None, shift: int) -> dict[str, Any] | None:
    target = random.gauss(db.rating() + shift, 60)
    found = pick(target - 50, target + 50, theme, seen())
    return found[0] if found else None


def ladder(start: int, step: int, n: int) -> list[dict[str, Any]]:
    """Puzzles that get steadily harder, for Rush and Streak."""
    skip, out = seen(14), []
    for i in range(n):
        target = min(start + step * i, 2100)
        found = pick(target - 30, target + 30, None, skip)
        if found:
            skip.add(found[0]["id"])
            out.append(found[0])
    return out


@lru_cache(maxsize=4)
def daily(day: str) -> dict[str, Any]:
    with bank() as con:
        n = con.execute("SELECT COUNT(*) c FROM puzzles WHERE rating BETWEEN 950 AND 1250").fetchone()["c"]
        k = int(hashlib.sha256(day.encode()).hexdigest(), 16) % n
        # Selecting only the id lets SQLite stay inside the rating index instead of reading every puzzle.
        row = con.execute("SELECT id FROM puzzles WHERE rating BETWEEN 950 AND 1250 ORDER BY id LIMIT 1 OFFSET ?", (k,)).fetchone()
        return to_dict(con.execute("SELECT * FROM puzzles WHERE id=?", (row["id"],)).fetchone())


def expected(mine: float, theirs: float) -> float:
    return 1 / (1 + 10 ** ((theirs - mine) / 400))


def record(pid: int, solved: bool, ms: int, mode: str, hinted: bool) -> dict[str, Any]:
    """Store an attempt; in rated mode also move the rating. Failures come back for review."""
    puzzle = get(pid)
    if puzzle is None:
        raise KeyError(pid)
    before = after = db.rating()
    with db.connect() as con:
        if mode == "rated":
            n = con.execute("SELECT COUNT(*) c FROM attempts WHERE mode='rated'").fetchone()["c"]
            k = 40 if n < 30 else 24 if n < 100 else 16
            change = k * ((1 if solved else 0) - expected(before, puzzle["rating"]))
            if hinted:  # a hint never earns points, but it does not cost any either
                change = 0
            after = max(400.0, before + change)
            con.execute("INSERT INTO ratings VALUES(?,?,?)", (time.time(), "puzzle", after))
        if not hinted or not solved:
            row = con.execute("SELECT themes FROM attempts WHERE pid=? LIMIT 1", (pid,)).fetchone()
            themes = row["themes"] if row else " ".join(t["id"] for t in puzzle["themes"])
            con.execute(
                "INSERT INTO attempts(ts, mode, pid, rating, themes, solved, ms, mine) VALUES(?,?,?,?,?,?,?,?)",
                (time.time(), mode, pid, puzzle["rating"], themes, int(solved), ms, before),
            )
    if mode == "review" or not solved:
        db.schedule("puzzle", str(pid), solved)
    db.log("review" if mode == "review" else "puzzle", solved)
    return {"before": round(before), "rating": round(after), "change": round(after) - round(before)}


def walkthrough(puzzle: dict[str, Any]) -> list[dict[str, str]]:
    """The solution, move by move, in words."""
    board = chess.Board(puzzle["fen"])
    board.push_uci(puzzle["moves"][0])
    out = []
    line = [chess.Move.from_uci(u) for u in puzzle["moves"][1:]]
    for i, move in enumerate(line):
        dots = "." if board.turn == chess.WHITE else "..."
        item = {"san": f"{board.fullmove_number}{dots}{board.san(move)}", "text": ""}
        if i % 2 == 0:
            item["text"] = describe(board, move, line[i:]).text
        out.append(item)
        board.push(move)
    return out


def theme_stats() -> list[dict[str, Any]]:
    """Per theme: how often solved, compared with what the ratings predict."""
    tally: dict[str, list[float]] = {}
    with db.connect() as con:
        rows = con.execute(
            "SELECT themes, solved, rating, mine FROM attempts WHERE mode!='set' ORDER BY ts DESC LIMIT 2000"
        ).fetchall()
    for r in rows:
        for t in r["themes"].split():
            if t in THEMES:
                s = tally.setdefault(t, [0, 0, 0])
                s[0] += 1
                s[1] += r["solved"]
                s[2] += expected(r["mine"], r["rating"])
    out = []
    for t, (n, ok, exp) in tally.items():
        out.append(
            {"id": t, "name": THEMES[t][0], "n": int(n), "solved": round(100 * ok / n),
             # Pull small samples toward "as expected" so two misses don't crown a weakness.
             "edge": round(100 * (ok - exp) / (n + 5), 1)}
        )
    return sorted(out, key=lambda x: x["edge"])


def focus_theme() -> dict[str, str]:
    """What to train next: the weakest theme with enough data, else the next core theme."""
    stats = {s["id"]: s for s in theme_stats()}
    weak = [s for s in stats.values() if s["n"] >= 5 and s["edge"] < -3 and s["id"] in THEMES]
    if weak:
        return {"id": weak[0]["id"], "name": weak[0]["name"], "why": f"You solve {weak[0]['solved']}% of these, below what your rating predicts."}
    for t in CORE:
        if stats.get(t, {}).get("n", 0) < 12:
            return {"id": t, "name": THEMES[t][0], "why": THEMES[t][1]}
    t = CORE[int(time.time() // 86400) % len(CORE)]
    return {"id": t, "name": THEMES[t][0], "why": THEMES[t][1]}


# --- Repetition sets (the "Woodpecker" idea: same puzzles again, faster) -----------------


def create_set(size: int) -> int:
    mine = db.rating()
    chosen: dict[int, None] = {}
    share = max(1, size // len(CORE)) + 1
    for theme in CORE:
        for p in pick(mine - 300, mine - 50, theme, seen() | set(chosen), share):
            chosen[p["id"]] = None
    pids = list(chosen)
    random.shuffle(pids)
    pids = pids[:size]
    with db.connect() as con:
        n = con.execute("SELECT COUNT(*) c FROM sets").fetchone()["c"] + 1
        cur = con.execute(
            "INSERT INTO sets(name, created, pids) VALUES(?,?,?)", (f"Set {n}", time.time(), json.dumps(pids))
        )
        assert cur.lastrowid
        return cur.lastrowid


def list_sets() -> list[dict[str, Any]]:
    with db.connect() as con:
        out = []
        for s in con.execute("SELECT * FROM sets ORDER BY id DESC"):
            cycles = [dict(c) for c in con.execute("SELECT * FROM set_cycles WHERE set_id=? ORDER BY id", (s["id"],))]
            out.append({"id": s["id"], "name": s["name"], "size": len(json.loads(s["pids"])), "cycles": cycles})
    return out


def set_next(set_id: int) -> dict[str, Any]:
    with db.connect() as con:
        s = con.execute("SELECT * FROM sets WHERE id=?", (set_id,)).fetchone()
        if s is None:
            raise KeyError(set_id)
        pids = json.loads(s["pids"])
        c = con.execute("SELECT * FROM set_cycles WHERE set_id=? AND finished IS NULL", (set_id,)).fetchone()
        if c is None:
            con.execute(
                "INSERT INTO set_cycles(set_id, started, pos, correct, ms) VALUES(?,?,0,0,0)", (set_id, time.time())
            )
            c = con.execute("SELECT * FROM set_cycles WHERE set_id=? AND finished IS NULL", (set_id,)).fetchone()
    return {"puzzle": get(pids[c["pos"]]), "pos": c["pos"], "size": len(pids), "correct": c["correct"]}


def set_result(set_id: int, pid: int, solved: bool, ms: int) -> dict[str, Any]:
    record(pid, solved, ms, "set", False)
    with db.connect() as con:
        size = len(json.loads(con.execute("SELECT pids FROM sets WHERE id=?", (set_id,)).fetchone()["pids"]))
        con.execute(
            "UPDATE set_cycles SET pos=pos+1, correct=correct+?, ms=ms+? WHERE set_id=? AND finished IS NULL",
            (int(solved), min(ms, 180_000), set_id),
        )
        c = con.execute("SELECT * FROM set_cycles WHERE set_id=? AND finished IS NULL", (set_id,)).fetchone()
        over = c["pos"] >= size
        if over:
            con.execute("UPDATE set_cycles SET finished=? WHERE id=?", (time.time(), c["id"]))
        return {"finished": over, "correct": c["correct"], "size": size, "ms": c["ms"]}
