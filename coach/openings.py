"""Opening courses: parsing, progress and drill scheduling."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

import chess

from . import book, db
from .content.openings import COURSES

TOKEN = re.compile(r"\{([^}]*)\}|(\S+)")


def parse(moves: str) -> list[dict[str, Any]]:
    board, out = chess.Board(), []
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
    out = []
    for c in COURSES:
        lines = []
        for line in c["lines"]:
            moves = parse(line["moves"])
            boards = [chess.Board(m["fen"]) for m in moves]
            lines.append(
                {
                    "id": line["id"],
                    "ref": f"{c['id']}/{line['id']}",
                    "name": line["name"],
                    "kind": line["kind"],
                    "side": line.get("side", c["side"]),
                    "opening": book.opening_of(boards),
                    "moves": moves,
                }
            )
        out.append({**c, "lines": lines})
    return out


def with_progress() -> list[dict[str, Any]]:
    steps, due = db.card_steps("opening"), set(db.due_cards("opening"))
    return [
        {
            **c,
            "lines": [
                {**line, "step": steps.get(line["ref"]), "due": line["ref"] in due} for line in c["lines"]
            ],
        }
        for c in courses()
    ]
