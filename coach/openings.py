"""Opening courses: parsing, progress, likely mistakes, and where your own games left the line."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import chess

from . import book, db
from .content.openings import COURSES
from .review import parse_pgn

TOKEN = re.compile(r"\{([^}]*)\}|(\S+)")
MISTAKES = Path(__file__).parent / "content" / "mistakes.json"  # made by tools/opening_mistakes.py


def parse(moves: str, start: chess.Board | None = None) -> list[dict[str, Any]]:
    board, out = start.copy() if start else chess.Board(), []
    for note, token in TOKEN.findall(moves):
        if note:
            out[-1]["note"] = note.strip()
        else:
            move = board.parse_san(token)
            out.append({"san": board.san(move), "uci": move.uci(), "note": ""})
            board.push(move)
            out[-1]["fen"] = board.fen()
    return out


@lru_cache(maxsize=1)
def courses() -> list[dict[str, Any]]:
    mistakes = json.loads(MISTAKES.read_text()) if MISTAKES.exists() else {}
    out = []
    for c in COURSES:
        lines = []
        for line in c["lines"]:
            moves, ref = parse(line["moves"]), f"{c['id']}/{line['id']}"
            boards = [chess.Board(m["fen"]) for m in moves]
            lines.append(
                {
                    "id": line["id"],
                    "ref": ref,
                    "name": line["name"],
                    "kind": line["kind"],
                    "side": c["side"],
                    "opening": book.opening_of(boards),
                    "moves": moves,
                    "mistakes": mistakes.get(ref, []),
                }
            )
        out.append({**c, "lines": lines})
    return out


@lru_cache(maxsize=2000)
def first_moves(pgn: str, count: int = 30) -> tuple[tuple[str, str, str], ...]:
    """(position before, move, move as text) for the first half-moves of a game."""
    game = parse_pgn(pgn)
    board, out = game.board(), []
    for move in list(game.mainline_moves())[:count]:
        out.append((board.epd(), move.uci(), board.san(move)))
        board.push(move)
    return tuple(out)


def my_games() -> list[dict[str, Any]]:
    with db.connect() as con:
        rows = con.execute("SELECT id, pgn, color, white, black, played FROM games ORDER BY played DESC LIMIT 300").fetchall()
    out = []
    for g in rows:
        try:
            plies = first_moves(g["pgn"])
        except ValueError:
            continue
        out.append({
            "game": g["id"], "color": g["color"], "date": db.when(g["played"]), "plies": plies,
            "opponent": g["black"] if g["color"] == "white" else g["white"],
        })
    return out


def in_games() -> dict[str, list[dict[str, Any]]]:
    """For each line, your games that followed it furthest, and who left it first."""
    lines = [l for c in courses() for l in c["lines"]]
    out: dict[str, list[dict[str, Any]]] = {}
    for g in my_games():
        played = [uci for _, uci, _ in g["plies"]]
        if not g["plies"] or g["plies"][0][0] != chess.Board().epd():
            continue

        def shared(line: dict[str, Any]) -> int:
            return next((i for i, (a, b) in enumerate(zip(line["moves"], played)) if a["uci"] != b), min(len(line["moves"]), len(played)))

        mine = [l for l in lines if l["side"] == g["color"]]
        best = max(mine, key=shared)
        k = shared(best)
        if k < 3:
            continue
        left = k < min(len(best["moves"]), len(played))
        out.setdefault(best["ref"], []).append({
            "game": g["game"], "date": g["date"], "opponent": g["opponent"], "ply": k,
            "left": None if not left else "you" if (k % 2 == 0) == (g["color"] == "white") else "they",
            "played": g["plies"][k][2] if left else None, "line": best["moves"][k]["san"] if left else None,
        })
    return out


def with_progress() -> list[dict[str, Any]]:
    from . import traps  # traps are built on top of this module

    skills = {s: (db.card_steps(s), set(db.due_cards(s))) for s in ("opening", "punish")}
    games = in_games()

    def show(line: dict[str, Any]) -> dict[str, Any]:
        ref = line["ref"]
        step, due = {s: skills[s][0].get(ref) for s in skills}, {s: ref in skills[s][1] for s in skills}
        return {
            **line, "moves": [{k: m[k] for k in ("san", "uci", "note")} for m in line["moves"]], "fen": line["moves"][-1]["fen"],
            "step": step["opening"], "due": due["opening"], "punish": {"step": step["punish"], "due": due["punish"]},
            "games": games.get(ref, []), "traps": traps.near_line(line),
        }

    return [{**c, "lines": [show(line) for line in c["lines"]]} for c in courses()]
