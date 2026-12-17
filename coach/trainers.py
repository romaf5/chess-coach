"""Special trainers: blunder preventer, finish the win, visualization, board vision."""

from __future__ import annotations

import asyncio
import random
from typing import Any

import chess

from . import db, puzzles
from .engine import pool
from .explain import capture_gain, describe, line_san, loose


async def _blunder_from(puzzle: dict[str, Any]) -> dict[str, Any] | None:
    """Every Lichess puzzle starts with a real blunder. Pair it with a sound alternative."""
    board = chess.Board(puzzle["fen"])
    bad = chess.Move.from_uci(puzzle["moves"][0])
    if board.legal_moves.count() < 8:
        return None
    lines = await pool.analyse(board, depth=13, multipv=4, seconds=0.8)
    after = board.copy()
    after.push(bad)
    cost = lines[0].win(board.turn) - (await pool.analyse(after, depth=13, seconds=0.8))[0].win(board.turn)
    sound = [l for l in lines if l.pv[0] != bad and lines[0].win(board.turn) - l.win(board.turn) < 5]
    if not sound or cost < 20 or lines[0].win(board.turn) < 25:
        return None
    good = random.choice(sound)
    punish = [chess.Move.from_uci(u) for u in puzzle["moves"][1:]]
    options = [
        {"uci": bad.uci(), "san": board.san(bad), "blunder": True,
         "text": f"{after.san(punish[0])} {describe(after, punish[0], punish).text}.", "line": line_san(after, punish, 5)},
        {"uci": good.pv[0].uci(), "san": board.san(good.pv[0]), "blunder": False,
         "text": f"{board.san(good.pv[0])} {describe(board, good.pv[0], good.pv).text}.", "line": line_san(board, good.pv, 5)},
    ]
    random.shuffle(options)
    return {"pid": puzzle["id"], "fen": board.fen(), "options": options}


async def blunder() -> dict[str, Any] | None:
    mine = db.rating()
    for _ in range(6):
        batch = puzzles.pick(mine - 200, mine + 150, None, puzzles.seen(), 4)
        found = [r for r in await asyncio.gather(*(_blunder_from(p) for p in batch)) if r]
        if found:
            return found[0]
    return None


async def winning_position() -> dict[str, Any] | None:
    """A position right after a successful combination: clearly won, still to be converted."""
    for _ in range(10):
        for p in puzzles.pick(700, 1500, random.choice(["crushing", "advantage"]), set(), 4):
            board = chess.Board(p["fen"])
            for uci in p["moves"]:
                board.push_uci(uci)
            me = not board.turn
            if board.is_game_over():
                continue
            line = (await pool.analyse(board, depth=14, seconds=0.6))[0]
            if line.mate is None and 350 <= line.for_side(me) <= 900:
                return {"fen": board.fen(), "color": "white" if me else "black", "pawns": round(line.for_side(me) / 100, 1)}
    return None


def visualize(hidden: int) -> dict[str, Any] | None:
    """Show a position, tell the next `hidden` moves in text only, ask for the move after that."""
    mine = db.rating()
    theme = "mateIn2" if hidden == 3 and random.random() < 0.5 else "short" if hidden == 3 else None
    found = puzzles.pick(mine - 350, mine, theme, puzzles.seen())
    if not found or len(found[0]["moves"]) <= hidden:
        return None
    p = found[0]
    board = chess.Board(p["fen"])
    shown = board.fen()
    told = board.variation_san([chess.Move.from_uci(u) for u in p["moves"][:hidden]])
    for uci in p["moves"][:hidden]:
        board.push_uci(uci)
    answer = chess.Move.from_uci(p["moves"][hidden])
    return {
        "pid": p["id"], "fen": shown, "told": told, "after": board.fen(), "answer": answer.uci(),
        "san": board.san(answer),
        "text": describe(board, answer, [chess.Move.from_uci(u) for u in p["moves"][hidden:]]).text,
        "color": "white" if board.turn else "black",
        # Any mate is a correct answer when the solution is mate.
        "mates": [m.uci() for m in board.legal_moves if _mates(board, m)] if _mates(board, answer) else [],
    }


def _mates(board: chess.Board, move: chess.Move) -> bool:
    board.push(move)
    mate = board.is_checkmate()
    board.pop()
    return mate


def vision(kind: str) -> dict[str, Any] | None:
    """Quick board-scanning exercises: find loose pieces, or all checks."""
    mine = db.rating()
    for p in puzzles.pick(mine - 300, mine + 200, None, set(), 40):
        board = chess.Board(p["fen"])
        board.push_uci(p["moves"][0])
        if board.is_check():
            continue
        if kind == "loose":
            found = [(s, g) for s, g in loose(board, not board.turn)]
            if 1 <= len(found) <= 3 and all(g >= 1 for _, g in found):
                return {"fen": board.fen(), "color": "white" if board.turn else "black",
                        "squares": [chess.square_name(s) for s, _ in found]}
        else:
            checks = [m for m in board.legal_moves if board.gives_check(m) and m.promotion in (None, chess.QUEEN)]
            if 2 <= len(checks) <= 5:
                return {"fen": board.fen(), "color": "white" if board.turn else "black",
                        "moves": [{"uci": m.uci(), "san": board.san(m),
                                   "safe": not board.is_capture(m) or capture_gain(board, m) >= 0} for m in checks]}
    return None
