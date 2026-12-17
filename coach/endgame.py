"""Endgame drills: random positions, judging each move, and a stubborn opponent."""

from __future__ import annotations

import random
from typing import Any

import chess

from . import db
from .content.endgames import DRILLS
from .engine import pool

BY_ID = {d["id"]: d for d in DRILLS}
HOLD_MOVES = 20  # surviving this many moves in a drawn position counts as holding it


def catalogue() -> list[dict[str, Any]]:
    done = db.done("endgame")
    return [{**d, "times": done.get(d["id"], 0)} for d in DRILLS]


def random_position(material: str) -> chess.Board:
    """A random position White wins, with nothing hanging and nobody in check."""
    white, black = material.split("v")
    while True:
        board = chess.Board(None)
        squares = random.sample(range(64), len(white) + len(black))
        for sq, sym in zip(squares, white + black.lower()):
            board.set_piece_at(sq, chess.Piece.from_symbol(sym))
        board.turn = chess.WHITE
        if not board.is_valid():
            continue
        king = board.king(chess.BLACK)
        assert king is not None
        near = chess.SquareSet(chess.BB_KING_ATTACKS[king])
        if any(near & board.pieces(t, chess.WHITE) for t in range(1, 6)):
            continue
        if any(chess.square_rank(p) > 3 for p in board.pieces(chess.PAWN, chess.WHITE)):
            continue
        if pool.verdict(board) == 1:
            return board


def start(drill_id: str) -> dict[str, Any]:
    d = BY_ID[drill_id]
    fen = random_position(d["random"]).fen() if d.get("random") and db.done("endgame").get(drill_id) else d["fen"]
    return {**d, "fen": fen}


async def outlook(board: chess.Board, me: chess.Color) -> int:
    """1 winning, 0 level, -1 losing for `me`: exact with few pieces, engine judgement otherwise."""
    exact = pool.verdict(board)
    if exact is not None:
        return exact if board.turn == me else -exact
    cp = (await pool.analyse(board, depth=18, seconds=1.0))[0].for_side(me)
    return 1 if cp >= 150 else -1 if cp <= -150 else 0


def tricky(board: chess.Board) -> chess.Move | None:
    """In a drawn position, pick the try that leaves the defender the fewest saving replies."""
    best: tuple[float, float] | None = None
    choice = None
    for move in board.legal_moves:
        board.push(move)
        mine = pool.verdict(board)
        if mine is None or mine == 1 or board.is_stalemate() or board.is_insufficient_material():
            board.pop()
            continue
        replies = holding = 0
        for reply in board.legal_moves:
            board.push(reply)
            replies += 1
            holding += pool.verdict(board) != 1
            board.pop()
        ease = holding / replies if replies else 1.0
        # Repeating is boring: push for progress when the tries are equally hard.
        repeat = 0.5 if board.is_repetition(2) else 0.0
        board.pop()
        score = (ease + repeat, random.random())
        if best is None or score < best:
            best, choice = score, move
    return choice


async def reply(board: chess.Board) -> chess.Move:
    if pool.verdict(board) == 0:
        move = tricky(board)
        if move:
            return move
    return await pool.best(board)


def promoted(board: chess.Board, me: chess.Color) -> bool:
    return bool(board.pieces(chess.QUEEN, me)) and not board.pieces(chess.QUEEN, not me)


async def step(drill_id: str, fen: str, moves: list[str], insist: bool) -> dict[str, Any]:
    """Judge the player's last move and, if the drill goes on, answer it."""
    d = BY_ID[drill_id]
    me = chess.WHITE if d["side"] == "white" else chess.BLACK
    board = chess.Board(fen)
    for uci in moves:
        board.push_uci(uci)
    started_with_queen = bool(chess.Board(fen).pieces(chess.QUEEN, me))
    played = (len(moves) + 1) // 2

    def finish(success: bool, message: str, **extra: Any) -> dict[str, Any]:
        if success:
            db.mark_done("endgame", drill_id)
        db.log("endgame", success)
        return {"status": "success" if success else "failed", "message": message, **extra}

    def over() -> dict[str, Any] | None:
        if board.is_checkmate():
            won = board.turn != me
            return finish(won, "Checkmate. Well done!" if won else "You got mated. Try again.")
        if board.is_stalemate() or board.is_insufficient_material() or board.is_repetition(3) or board.halfmove_clock >= 100:
            why = "stalemate" if board.is_stalemate() else "not enough material" if board.is_insufficient_material() else "repetition" if board.is_repetition(3) else "the 50-move rule"
            if d["goal"] == "draw":
                return finish(True, f"Draw by {why}. That is exactly what you needed.")
            return finish(False, f"Draw by {why}. The win slipped away. Try again.")
        return None

    if end := over():
        return end
    now = await outlook(board, me)
    need = 1 if d["goal"] == "win" else 0
    if now < need and not insist:
        previous = board.copy()
        previous.pop()
        before = await outlook(previous, me)
        if before >= need:
            good = await pool.best(previous)
            return {
                "status": "slipped",
                "message": "That lets the win slip: with best play this is now a draw." if need == 1 and now == 0
                else "That loses. The position was still holdable a move ago.",
                "better": previous.san(good),
            }
    if d["goal"] == "win" and now == 1 and promoted(board, me) and not started_with_queen:
        return finish(True, "You have a new queen and the win is secure. The rest is the queen mate you already know.")
    if d["goal"] == "draw" and now >= 0 and played >= HOLD_MOVES:
        return finish(True, "You held the draw for twenty moves. That would be half a point in a real game.")
    move = await reply(board)
    san = board.san(move)
    board.push(move)
    answer = {"reply": move.uci(), "reply_san": san}
    if end := over():
        return {**end, **answer}
    return {"status": "playing", "message": "", **answer}
