"""Everything the app teaches is checked: legal, and sound according to engine and tablebases."""

import asyncio

import chess
import pytest

from coach import openings
from coach.content.classics import CLASSICS
from coach.content.endgames import DRILLS
from coach.content.lessons import LESSONS
from coach.engine import Pool
from coach.explain import THEMES
from coach.review import parse_pgn


def with_engine(job):
    async def run():
        pool = Pool()
        await pool.start()
        try:
            return await job(pool)
        finally:
            await pool.stop()

    return asyncio.run(run())


def test_opening_moves_are_sound():
    """No move we teach may cost more than about half a pawn."""

    async def job(pool):
        async def loss(ref, board, move):
            after = board.copy()
            after.push_uci(move["uci"])
            for depth in (16, 21):  # a quick score wobbles, so look deeper before calling a move bad
                best, got = await asyncio.gather(
                    pool.analyse(board, depth=depth, seconds=20), pool.analyse(after, depth=depth, seconds=20))
                cost = best[0].for_side(board.turn) - got[0].for_side(board.turn)
                if cost <= 80:
                    break
            return ref, move["san"], cost

        jobs = []
        for course in openings.courses():
            for line in course["lines"]:
                board = chess.Board()
                for move in line["moves"]:
                    if board.turn == (line["side"] == "white"):
                        jobs.append(loss(line["ref"], board.copy(), move))
                    board.push_uci(move["uci"])
        return await asyncio.gather(*jobs)

    bad = [x for x in with_engine(job) if x[2] > 80]
    assert not bad


def test_endgame_goals_are_true():
    async def job(pool):
        out = []
        for d in DRILLS:
            board = chess.Board(d["fen"])
            assert board.is_valid(), d["id"]
            assert board.turn == (d["side"] == "white"), d["id"]
            verdict = pool.verdict(board)
            cp = (await pool.analyse(board, depth=22, seconds=3))[0].for_side(board.turn)
            out.append((d["id"], d["goal"], verdict, cp))
        return out

    for name, goal, verdict, cp in with_engine(job):
        if verdict is not None:
            assert verdict == (1 if goal == "win" else 0), name
        elif goal == "win":
            assert cp > 250, name
        else:
            assert abs(cp) < 60, name


def test_lessons():
    for lesson in LESSONS:
        assert all(t in THEMES for t in lesson["practice"])
        for page in lesson["pages"]:
            if "fen" in page:
                assert chess.Board(page["fen"]).is_valid(), lesson["id"]
            if "ask" in page:
                assert 0 <= page["answer"] < len(page["options"])

    async def job(pool):
        for lesson in LESSONS:
            for page in lesson["pages"]:
                for uci in page.get("find", []):
                    board = chess.Board(page["fen"])
                    best = (await pool.analyse(board, depth=18))[0]
                    after = board.copy()
                    after.push_uci(uci)
                    got = (await pool.analyse(after, depth=18))[0]
                    assert best.win(board.turn) - got.win(board.turn) < 8, (lesson["id"], uci)

    with_engine(job)


@pytest.mark.parametrize("game", CLASSICS, ids=lambda g: g["id"])
def test_classics_end_in_mate(game):
    assert parse_pgn(game["pgn"]).end().board().is_checkmate()
