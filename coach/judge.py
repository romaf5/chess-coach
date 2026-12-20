"""Rates a single move. A bad one comes with its punishment, move by move, in plain words."""

from __future__ import annotations

import asyncio
from collections import Counter
from typing import Any

import chess

from . import traps
from .engine import Line, pool
from .explain import VALUE, at, describe, explain_mistake, join, material, name
from .review import INACCURACY, label


def lost_and_got(before: chess.Board, after: chess.Board, me: chess.Color) -> str:
    """'a knight for a pawn': what `me` gave up between two positions, or '' if that is nothing."""
    def gone(color: chess.Color) -> Counter[int]:
        return Counter({t: max(0, len(before.pieces(t, color)) - len(after.pieces(t, color))) for t in VALUE})

    lost, got = gone(me), gone(not me)
    lost, got = lost - got, got - lost
    for a, b in ((chess.KNIGHT, chess.BISHOP), (chess.BISHOP, chess.KNIGHT)):  # an even trade
        even = min(lost[a], got[b])
        lost[a] -= even
        got[b] -= even

    def words(pieces: Counter[int]) -> str:
        found = [(t, pieces[t]) for t in sorted(VALUE, key=lambda t: -VALUE[t]) if pieces[t] > 0]
        return join(f"a {name(t)}" if n == 1 else f"{('two', 'three', 'four')[min(n, 4) - 2]} {name(t)}s" for t, n in found) if found else ""

    return " for ".join(x for x in (words(lost), words(got)) if x) if words(lost) else ""


def punishment(before: chess.Board, move: chess.Move, reply: Line) -> dict[str, Any]:
    """The engine's answer to `move`, cut off where the damage is done.

    `steps` are the moves to play out, `cost` what they win ('' when nothing falls), `mate` whether they mate.
    """
    me = before.turn
    after = before.copy(stack=False)
    after.push(move)
    punisher_mates = reply.mate is not None and (reply.mate > 0) == (me == chess.BLACK)

    boards, board = [], after.copy(stack=False)
    for m in reply.pv[:12]:
        board.push(m)
        boards.append(board.copy(stack=False))
    # What is lost once the answer to each punishing move is on the board too.
    start = material(before, me)
    loss = {i: start - max(material(b, me) for b in boards[i : i + 2]) for i in range(0, max(0, min(9, len(boards) - 1)), 2)}

    if punisher_mates and boards and boards[-1].is_checkmate():
        n = len(boards)
    elif loss and (top := max(loss.values())) >= 1:
        enough = top if top < 3 else top - 1  # do not play on for a last pawn
        n = next(i for i in loss if loss[i] >= enough) + 1
        if material(boards[n - 1], me) != material(boards[n], me):
            n += 1  # show the recapture as well
    else:
        n = min(3, len(boards))

    steps, board = [], after.copy(stack=False)
    for i, m in enumerate(reply.pv[:n]):
        text = describe(board, m, reply.pv[i:]).text if board.turn != me else ""
        if "most useful quiet move" in text:  # says nothing here
            text = ""
        taken_back = i + 1 < len(reply.pv) and reply.pv[i + 1].to_square == m.to_square
        if text.startswith("trades") and board.is_capture(m) and not taken_back:
            text = f"takes the {at(board, m.to_square)}, and taking back would cost more"
        steps.append({"uci": m.uci(), "san": board.san(m), "text": text})
        board.push(m)
    return {"steps": steps, "cost": lost_and_got(before, board, me), "mate": board.is_checkmate()}


async def judge(board: chess.Board) -> dict[str, Any]:
    """Rate the last move on the board and explain it if it was bad."""
    before = board.copy()
    move = before.pop()
    best, reply = await asyncio.gather(pool.analyse(before, depth=14, seconds=1), pool.analyse(board, depth=14, seconds=1))
    me = before.turn
    is_best = move == best[0].pv[0]
    drop = 0.0 if is_best or board.is_checkmate() else max(0.0, best[0].win(me) - reply[0].win(me))
    out: dict[str, Any] = {
        "label": "best" if is_best or board.is_checkmate() else label(drop, False), "drop": round(drop, 1), "san": before.san(move),
        "cp": max(-1500, min(1500, reply[0].cp)), "mate": reply[0].mate, "win": round(reply[0].win(chess.WHITE), 1),
        "best": best[0].pv[0].uci(), "best_san": before.san(best[0].pv[0]),
        "why": "", "better": "", "punishment": None, "trap": None,
    }
    trap = traps.known(before, move)
    if trap or drop >= INACCURACY:
        told = explain_mistake(before, move, best[0], reply[0])
        out.update(why=told["why"], better=told["better"], category=told["category"])
    if drop >= INACCURACY:
        out["punishment"] = punishment(before, move, reply[0])
    if trap:  # tell it the way the trap page does, even when a quick search thinks the bait is just about fine
        end = board.copy(stack=False)
        for m in trap["fall"][1:]:
            end.push_uci(m["uci"])
        steps = [{"uci": m["uci"], "san": m["san"], "text": m["note"]} for m in trap["fall"][1:]]
        cost, mate = lost_and_got(before, end, me) or trap.get("loss", ""), end.is_checkmate()  # some stories stop just before the piece falls
        end_of_story = (f"{steps[0]['san']} is checkmate." if mate and len(steps) == 1 else "It can end in checkmate." if mate
                        else f"It costs {cost}." if cost else "It gives your opponent the better position.")
        out.update(label=label(max(drop, INACCURACY), False), trap={"id": trap["id"], "name": trap["name"]},
                   why=f"This is the bait in a known trap ({trap['name']}). {end_of_story}",
                   punishment={"steps": steps, "cost": cost, "mate": mate})
    elif drop < INACCURACY:
        out["why"] = f"{out['san']} {describe(before, move, best[0].pv if is_best else None).text}."
    return out
