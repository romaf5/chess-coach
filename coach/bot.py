"""Opponents that lose like humans do.

Stockfish's own strength limit bottoms out around 1320, far too strong for a
900 player. Below that we pick moves ourselves from a shallow search:
  * usually a reasonable move, with more scatter at lower levels;
  * sometimes the bot is "blind": it plays a natural-looking move without
    checking whether it is safe, which is how real beginners hang pieces.
"""

from __future__ import annotations

import math
import random

import chess

from .engine import pool
from .explain import VALUE

NATIVE_FROM = 1320

# elo: (spread in centipawns, chance of a "blind" move, how much sense a blind move makes)
# Tuned by self-play, see tools/calibrate_bots.py
LEVELS = {
    400: (400, 0.90, 0.35),
    600: (260, 0.72, 0.60),
    800: (135, 0.50, 0.85),
    1000: (80, 0.30, 1.0),
    1200: (55, 0.19, 1.0),
    1320: (45, 0.14, 1.0),
}


def params(elo: int) -> tuple[float, ...]:
    """Settings for any rating, interpolated between the tuned levels."""
    elo = max(min(LEVELS), min(max(LEVELS), elo))
    low = max(k for k in LEVELS if k <= elo)
    high = min(k for k in LEVELS if k >= elo)
    t = (elo - low) / (high - low) if high > low else 0
    return tuple(a + t * (b - a) for a, b in zip(LEVELS[low], LEVELS[high]))


def center(square: int) -> float:
    return 3.5 - max(abs(chess.square_file(square) - 3.5), abs(chess.square_rank(square) - 3.5))


def natural_score(board: chess.Board, move: chess.Move) -> float:
    """How tempting a move looks if you never ask what the opponent can do next."""
    piece = board.piece_type_at(move.from_square)
    score = 0.0
    if board.is_capture(move):
        score += 1.5 * VALUE[board.piece_type_at(move.to_square) or chess.PAWN]
    if move.promotion:
        score += 8
    if board.gives_check(move):
        score += 1.5
    if board.is_castling(move):
        score += 3
    if piece != chess.KING:
        score += 0.5 * (center(move.to_square) - center(move.from_square))
    home = 0 if board.turn == chess.WHITE else 7
    if piece in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(move.from_square) == home:
        score += 1.2
    if piece == chess.KING:
        score -= 1.5
    return score


def weighted(moves: list[chess.Move], weights: list[float]) -> chess.Move:
    return random.choices(moves, weights=weights)[0]


async def choose(board: chess.Board, elo: int) -> chess.Move:
    if elo >= NATIVE_FROM:
        return await pool.play_limited(board, elo)
    spread, blind, sense = params(elo)
    legal = list(board.legal_moves)
    if len(legal) == 1:
        return legal[0]
    if random.random() < blind:
        scores = [natural_score(board, m) for m in legal]
        return weighted(legal, [math.exp(s * sense) for s in scores])
    lines = await pool.analyse(board, depth=8, multipv=min(10, len(legal)), seconds=0.5)
    best = lines[0].for_side(board.turn)
    cap = lambda v: max(-1500, min(1500, v))
    return weighted(
        [line.pv[0] for line in lines],
        [math.exp(-(cap(best) - cap(line.for_side(board.turn))) / spread) for line in lines],
    )
