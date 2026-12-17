"""Opening names by position (Lichess opening list, so transpositions are recognised)."""

from __future__ import annotations

from functools import lru_cache

import chess

from . import config


def key(board: chess.Board) -> str:
    return " ".join(board.fen(en_passant="legal").split()[:4])


@lru_cache(maxsize=1)
def names() -> dict[str, tuple[str, str]]:
    out: dict[str, tuple[str, str]] = {}
    if not config.OPENINGS_TSV.exists():
        return out
    for row in config.OPENINGS_TSV.read_text().splitlines():
        eco, name, pgn = row.split("\t")[:3]
        board = chess.Board()
        for token in pgn.split():
            if not token[0].isdigit():
                board.push_san(token)
        out[key(board)] = (eco, name)
    return out


def name_of(board: chess.Board) -> str | None:
    hit = names().get(key(board))
    return hit[1] if hit else None


def opening_of(boards: list[chess.Board]) -> str:
    """The most specific opening name reached in a game."""
    for board in reversed(boards[:40]):
        if found := name_of(board):
            return found
    return "Unusual opening"
