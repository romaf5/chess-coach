"""A small pool of Stockfish processes plus the endgame tablebases."""

from __future__ import annotations

import asyncio
import math
import os
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, AsyncIterator

import chess
import chess.engine
import chess.syzygy

from . import config
from .setup_data import find_engine

MATE = 100_000


@dataclass
class Line:
    """One engine line. `cp` and `mate` are from White's point of view."""

    cp: int
    mate: int | None
    pv: list[chess.Move]
    depth: int

    def for_side(self, color: chess.Color) -> int:
        return self.cp if color == chess.WHITE else -self.cp

    def win(self, color: chess.Color) -> float:
        return win_percent(self.for_side(color))


def win_percent(cp: int) -> float:
    """Chance of winning (0-100) for a centipawn score; same curve Lichess uses."""
    cp = max(-2000, min(2000, cp))
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def to_line(info: dict[str, Any]) -> Line:
    score = info["score"].white()
    return Line(
        cp=score.score(mate_score=MATE),
        mate=score.mate(),
        pv=list(info.get("pv", [])),
        depth=info.get("depth", 0),
    )


class Pool:
    def __init__(self) -> None:
        self.size = max(2, min(8, (os.cpu_count() or 4) // 2))
        self.free: asyncio.Queue[chess.engine.Protocol] = asyncio.Queue()
        self.all: list[chess.engine.Protocol] = []
        # Reviews may use most engines, but one always stays free for the board.
        self.background = asyncio.Semaphore(self.size - 1)
        self.tables: chess.syzygy.Tablebase | None = None

    async def _spawn(self) -> chess.engine.Protocol:
        path = find_engine()
        if not path:
            raise RuntimeError("Stockfish is missing. Run: python -m coach.setup_data")
        _, engine = await chess.engine.popen_uci(path)
        options: dict[str, Any] = {"Threads": 1, "Hash": 64}
        if config.SYZYGY.exists():
            options["SyzygyPath"] = str(config.SYZYGY)
        await engine.configure(options)
        self.all.append(engine)
        return engine

    async def start(self) -> None:
        for engine in await asyncio.gather(*(self._spawn() for _ in range(self.size))):
            self.free.put_nowait(engine)
        if config.SYZYGY.exists():
            self.tables = chess.syzygy.open_tablebase(str(config.SYZYGY))

    async def stop(self) -> None:
        for engine in self.all:
            try:
                await asyncio.wait_for(engine.quit(), 2)
            except (asyncio.TimeoutError, chess.engine.EngineError):
                pass
        self.all.clear()
        if self.tables:
            self.tables.close()

    @asynccontextmanager
    async def use(self) -> AsyncIterator[chess.engine.Protocol]:
        engine = await self.free.get()
        try:
            yield engine
        finally:
            if engine.returncode.done():  # it crashed: replace it so the pool never shrinks
                self.all.remove(engine)
                engine = await self._spawn()
            self.free.put_nowait(engine)

    async def analyse(
        self, board: chess.Board, *, depth: int = 16, multipv: int = 1, seconds: float | None = 2.0,
        fresh: bool = False,
    ) -> list[Line]:
        """Best lines, best first. A finished game returns a single line with no moves.

        The engine remembers earlier positions, so the same position can score a little differently
        from one call to the next. `fresh` clears that memory first, and without a time limit
        (`seconds=None`) the result is the same every time, on any computer.
        """
        if board.is_checkmate():
            return [Line(-MATE if board.turn == chess.WHITE else MATE, 0, [], 0)]
        if not any(board.legal_moves) or board.is_insufficient_material():
            return [Line(0, None, [], 0)]
        async with self.use() as engine:
            infos = await engine.analyse(
                board, chess.engine.Limit(depth=depth, time=seconds), multipv=multipv,
                game=object() if fresh else None,  # a new game makes Stockfish clear its memory
            )
        return [to_line(i) for i in infos if "score" in i and i.get("pv")]

    async def play_limited(self, board: chess.Board, elo: int) -> chess.Move:
        async with self.use() as engine:
            low, high = engine.options["UCI_Elo"].min, engine.options["UCI_Elo"].max
            result = await engine.play(
                board,
                chess.engine.Limit(time=0.15),
                options={"UCI_LimitStrength": True, "UCI_Elo": max(low, min(high, elo))},
            )
        assert result.move is not None
        return result.move

    async def best(self, board: chess.Board, seconds: float = 0.4) -> chess.Move:
        async with self.use() as engine:
            result = await engine.play(board, chess.engine.Limit(time=seconds))
        assert result.move is not None
        return result.move

    def verdict(self, board: chess.Board) -> int | None:
        """Exact result for the side to move: 1 win, 0 draw, -1 loss, None if not in the tables."""
        if self.tables is None or len(board.piece_map()) > 5 or board.castling_rights:
            return None
        wdl = self.tables.get_wdl(board)
        return None if wdl is None else (wdl == 2) - (wdl == -2)


pool = Pool()
