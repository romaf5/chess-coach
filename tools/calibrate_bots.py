"""Self-play check that the bot levels are really about 200 points apart.

    python tools/calibrate_bots.py [games per pair]

The anchor is Stockfish's own UCI_Elo=1320 setting, its lowest official level.
"""

import asyncio
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import chess

from coach import bot
from coach.engine import pool

LEVELS = [400, 600, 800, 1000, 1200]


async def game(white: int, black: int) -> float:
    board = chess.Board()
    while not board.is_game_over(claim_draw=True) and board.ply() < 240:
        elo = white if board.turn else black
        board.push(await (bot.choose(board, elo) if elo else pool.play_limited(board, 1320)))
    if board.is_checkmate():
        return 0.0 if board.turn else 1.0
    if board.ply() >= 240:
        cp = (await pool.analyse(board, depth=10))[0].cp
        return 1.0 if cp > 300 else 0.0 if cp < -300 else 0.5
    return 0.5


async def pair(a: int, b: int, n: int) -> None:
    results = await asyncio.gather(*(game(a, b) if i % 2 else game(b, a) for i in range(n)))
    score = sum(r if i % 2 else 1 - r for i, r in enumerate(results)) / n
    s = min(0.99, max(0.01, score))
    diff = -400 * math.log10(1 / s - 1)
    print(f"{a:>5} vs {b or 'SF1320':>6}: {score:5.1%}  about {diff:+.0f} points", flush=True)


async def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    pool.size = min(40, os.cpu_count() or 4)
    await pool.start()
    await asyncio.gather(*(pair(hi, lo, n) for lo, hi in zip(LEVELS, LEVELS[1:])), pair(1200, 0, n), pair(1000, 0, n))
    await pool.stop()


asyncio.run(main())
