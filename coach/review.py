"""Full-game analysis: accuracy, move labels, explanations and takeaways."""

from __future__ import annotations

import asyncio
import io
import math
import statistics
from collections import Counter
from typing import Any, Callable

import chess
import chess.pgn

from . import book
from .engine import Line, pool
from .explain import CATEGORIES, describe, explain_mistake, line_san, material, phase

DEPTH = 16
INACCURACY, MISTAKE, BLUNDER = 5, 10, 15  # drop in winning chances, percentage points


def parse_pgn(text: str) -> chess.pgn.Game:
    game = chess.pgn.read_game(io.StringIO(text.strip()))
    if game is None or (not any(game.mainline_moves()) and "FEN" not in game.headers):
        raise ValueError("No moves found. Paste the full PGN of a game.")
    if game.errors:
        raise ValueError(f"This PGN has a move I can't read: {game.errors[0]}")
    return game


def move_accuracy(drop: float) -> float:
    return max(0.0, min(100.0, 103.1668 * math.exp(-0.04354 * max(0.0, drop)) - 3.1669))


def game_accuracy(drops: list[float], wins: list[float]) -> float | None:
    """Lichess-style: moves in sharp phases weigh more, and one disaster still hurts."""
    if not drops:
        return None
    acc = [move_accuracy(d) for d in drops]
    size = max(2, min(8, len(wins) // 10))
    weights = []
    for i in range(len(acc)):
        window = wins[max(0, 2 * i - size) : 2 * i + size] or [50, 50]
        weights.append(max(0.5, min(12.0, statistics.pstdev(window))))
    weighted = sum(a * w for a, w in zip(acc, weights)) / sum(weights)
    harmonic = len(acc) / sum(1 / max(a, 1) for a in acc)
    return round((weighted + harmonic) / 2, 1)


def label(drop: float, is_best: bool) -> str:
    if drop >= BLUNDER:
        return "blunder"
    if drop >= MISTAKE:
        return "mistake"
    if drop >= INACCURACY:
        return "inaccuracy"
    if is_best:
        return "best"
    return "excellent" if drop < 2 else "good"


async def analyse_positions(
    boards: list[chess.Board], multipv: int = 1, tick: Callable[[], None] = lambda: None
) -> list[list[Line]]:
    async def one(board: chess.Board) -> list[Line]:
        async with pool.background:
            lines = await pool.analyse(board, depth=DEPTH, multipv=multipv, seconds=1.5)
        tick()
        return lines

    return await asyncio.gather(*(one(b) for b in boards))


def clocks(game: chess.pgn.Game) -> list[float | None]:
    """Seconds spent on each move, when the PGN has clock data."""
    base, inc = 0.0, 0.0
    tc = game.headers.get("TimeControl", "")
    if "/" in tc:  # correspondence: the clock says nothing about thinking time
        return [None] * sum(1 for _ in game.mainline())
    if tc not in ("", "-", "?"):
        parts = tc.split("+")
        try:
            base, inc = float(parts[0]), float(parts[1]) if len(parts) > 1 else 0.0
        except ValueError:
            pass
    left: dict[bool, float | None] = {True: base or None, False: base or None}
    out: list[float | None] = []
    for node in game.mainline():
        mover = not node.turn()
        now, prev = node.clock(), left[mover]
        out.append(max(0.0, round(prev - now + inc, 1)) if now is not None and prev is not None else None)
        left[mover] = now
    return out


async def review(
    game: chess.pgn.Game, me: chess.Color, progress: Callable[[int, int], None] = lambda done, total: None
) -> dict[str, Any]:
    """Analyse a game from `me`'s side. Returns a JSON-ready report including `mistakes`."""
    board = game.board()
    boards, moves = [board.copy()], list(game.mainline_moves())
    for m in moves:
        board.push(m)
        boards.append(board.copy())
    finished = 0

    def tick() -> None:
        nonlocal finished
        finished += 1
        progress(finished, len(boards))

    lines = await analyse_positions(boards, tick=tick)
    spent = clocks(game)

    plies: list[dict[str, Any]] = []
    mistakes: list[dict[str, Any]] = []
    drops: dict[bool, list[float]] = {True: [], False: []}
    wins = [lines[0][0].win(chess.WHITE)]
    last_book = -1
    for i, move in enumerate(moves):
        before, color = boards[i], boards[i].turn
        best, reply = lines[i][0], lines[i + 1][0]
        win0, win1 = best.win(color), reply.win(color)
        is_best = move == best.pv[0]
        drop = 0.0 if is_best else max(0.0, win0 - win1)
        wins.append(reply.win(chess.WHITE))
        in_book = last_book == i - 1 and book.name_of(boards[i + 1]) is not None
        if in_book:
            last_book = i
        kind = "book" if in_book and drop < MISTAKE else label(drop, is_best)
        drops[color].append(drop)
        entry: dict[str, Any] = {
            "san": before.san(move),
            "uci": move.uci(),
            "fen": boards[i + 1].fen(),
            "cp": max(-1500, min(1500, reply.cp)),
            "mate": reply.mate,
            "win": round(reply.win(chess.WHITE), 1),
            "label": kind,
            "best": best.pv[0].uci(),
            "best_san": before.san(best.pv[0]),
            "line": line_san(before, best.pv),
            "seconds": spent[i] if i < len(spent) else None,
        }
        if kind in ("inaccuracy", "mistake", "blunder"):
            told = explain_mistake(before, move, best, reply)
            entry["why"], entry["better"] = told["why"], told["better"]
            entry["category"] = told["category"]
            if color == me and kind != "inaccuracy":
                mistakes.append(
                    {
                        "ply": i,
                        "fen": before.fen(),
                        "played": move.uci(),
                        "best": best.pv[0].uci(),
                        "accept": [best.pv[0].uci()],
                        "category": told["category"],
                        "phase": phase(before, i),
                        "loss": round(drop, 1),
                        "text": f"{told['why']} Better was {told['better']}",
                        "seconds": entry["seconds"],
                    }
                )
        elif kind == "best" and color == me:
            entry["why"] = f"{entry['san']} {describe(before, move, best.pv).text}."
        plies.append(entry)

    # Only your mistakes become puzzles, so only they need the other good moves.
    for m, options in zip(mistakes, await analyse_positions([boards[m["ply"]] for m in mistakes], multipv=3)):
        top = options[0].win(me)
        good = [l.pv[0].uci() for l in options if top - l.win(me) < 4]
        m["accept"] = [m["best"], *(u for u in good if u not in (m["best"], m["played"]))]

    mine = [p for i, p in enumerate(plies) if boards[i].turn == me]
    theirs = [p for i, p in enumerate(plies) if boards[i].turn != me]
    peak = max((l[0].win(me) for l in lines), default=50)
    return {
        "start": boards[0].fen(),
        "plies": plies,
        "mistakes": mistakes,
        "accuracy": {
            "me": game_accuracy(drops[me], wins),
            "them": game_accuracy(drops[not me], wins),
        },
        "counts": {"me": Counter(p["label"] for p in mine), "them": Counter(p["label"] for p in theirs)},
        "opening": book.opening_of(boards),
        "peak": round(peak, 1),
        "takeaways": takeaways(mistakes, boards, lines, me, game.headers.get("Result", "*")),
    }


def takeaways(
    mistakes: list[dict[str, Any]],
    boards: list[chess.Board],
    lines: list[list[Line]],
    me: chess.Color,
    result: str,
) -> list[str]:
    """Two or three things worth remembering from the game."""
    out = []
    lost = result == ("0-1" if me == chess.WHITE else "1-0")
    won = result == ("1-0" if me == chess.WHITE else "0-1")
    first = 0 if boards[0].turn else 1

    def move_number(ply: int) -> int:
        """As shown in the move list, also when the game starts with Black to move."""
        return (ply + first) // 2 + 1

    if mistakes:
        worst = max(mistakes, key=lambda m: m["loss"])
        number = move_number(worst["ply"])
        out.append(f"The turning point was move {number}. {worst['text']}")
        category, n = Counter(m["category"] for m in mistakes).most_common(1)[0]
        if n >= 2:
            out.append(f"The same kind of mistake came up {n} times: {CATEGORIES[category].lower()}.")
    if not won and any(l[0].win(me) >= 85 for l in lines):
        at = next(i for i, l in enumerate(lines) if l[0].win(me) >= 85)
        out.append(f"You were winning by move {move_number(at)}. When ahead, trade pieces and keep it simple.")
    quick = [m for m in mistakes if m["seconds"] is not None and m["seconds"] < 4]
    if len(quick) >= 2:
        out.append(f"{len(quick)} of your mistakes were played in under 4 seconds. Slow down for one safety check.")
    if not castled(boards, me) and len(boards) > 30 and lost:
        out.append("Your king never castled. Getting it safe by move 10 avoids a lot of trouble.")
    if not out and len(boards) < 20:
        out.append("A very short game, so there is not much to learn from it.")
    if not out:
        out.append("A clean game: no serious mistakes. Play stronger opponents to get tested.")
    return out[:3]


def castled(boards: list[chess.Board], color: chess.Color) -> bool:
    return any(
        b.turn != color and b.move_stack and abs(b.peek().from_square - b.peek().to_square) == 2
        and b.piece_type_at(b.peek().to_square) == chess.KING
        for b in boards[1:]
    )


__all__ = ["parse_pgn", "review", "material"]
