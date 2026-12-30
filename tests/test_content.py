"""Everything the app teaches is checked: legal, and sound according to engine and tablebases."""

import asyncio

import chess
import pytest

from coach import openings, traps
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


def test_opponent_mistakes_can_be_punished():
    """Every mistake in the opening drills is by the other side, loses something, and has a good answer."""
    lines = {l["ref"]: l for c in openings.courses() for l in c["lines"]}

    async def job(pool):
        async def check(line, x):
            board = chess.Board()
            for m in line["moves"][: x["ply"]]:
                board.push_uci(m["uci"])
            assert board.turn != (line["side"] == "white") and x["uci"] != line["moves"][x["ply"]]["uci"], line["ref"]
            after = board.copy()
            after.push(after.parse_uci(x["uci"]))
            answer = after.copy()
            for s in x["steps"]:
                assert answer.san(answer.parse_uci(s["uci"])) == s["san"], line["ref"]
                answer.push_uci(s["uci"])
            assert x["cost"] or answer.is_checkmate(), line["ref"]
            first = after.copy()
            first.push_uci(x["steps"][0]["uci"])
            best, bad, good = await asyncio.gather(*(pool.analyse(b, depth=16, seconds=20) for b in (board, after, first)))
            them = board.turn
            return line["ref"], x["san"], best[0].win(them) - bad[0].win(them), bad[0].win(not them) - good[0].win(not them)

        return await asyncio.gather(*(check(l, x) for l in lines.values() for x in l["mistakes"]))

    found = with_engine(job)
    assert len(found) > 30 and not [f for f in found if f[2] < 7 or f[3] > 7]


def test_traps_keep_their_promises():
    """The mistake is a mistake, the punishment and the escape are good moves, and the prize is real."""

    async def job(pool):
        # Each look starts with a clear engine memory and has no time limit, so the numbers are the
        # same in every run and on every computer. Some baits cost only 5 to 7 points, close to the bar.
        def look(board, depth):
            return pool.analyse(board, depth=depth, seconds=None, fresh=True)

        async def drop(board, uci, depths=(16, 20)):
            """What a move costs, in winning chances. A second, deeper look before calling it bad."""
            after = board.copy()
            after.push_uci(uci)
            if after.is_checkmate():
                return 0.0
            for depth in depths:
                best, got = await asyncio.gather(look(board, depth), look(after, depth))
                cost = best[0].win(board.turn) - got[0].win(board.turn)
                if cost < 8:
                    break
            return cost

        async def check(t):
            bad, board, setter = [], chess.Board(), t["setter"] == "white"
            for m in t["lead"]:
                if t["play"] and board.turn == setter and (cost := await drop(board, m["uci"])) >= 10:
                    bad.append(f"{m['san']} is not worth playing: {cost:.0f}")
                board.push_uci(m["uci"])
            assert board.turn != setter, t["id"]

            fall = board.copy()
            # A bait that only gives up a good position is a mild mistake: the Vienna's exf4 costs about 6 points.
            if (cost := await drop(fall, t["fall"][0]["uci"], (20,))) < (4 if t["prize"] == "position" else 6):
                bad.append(f"{t['fall'][0]['san']} is no mistake: {cost:.1f}")
            for m in t["fall"]:
                if fall.turn == setter and (cost := await drop(fall, m["uci"])) >= 8:
                    bad.append(f"{m['san']} is not the punishment: {cost:.0f}")
                fall.push_uci(m["uci"])
            if t["prize"] == "mate":
                if not fall.is_checkmate():
                    bad.append("no mate")
            else:
                win = (await look(fall, 18))[0].win(setter)
                if win < (75 if t["prize"] == "material" else 52):  # "Better position": the Vienna is about half a pawn
                    bad.append(f"the prize is only {win:.0f}%")

            for m in t["safe"]:
                if board.turn != setter and (cost := await drop(board, m["uci"])) >= 8:
                    bad.append(f"{m['san']} is not safe: {cost:.0f}")
                board.push_uci(m["uci"])
            return t["id"], bad

        return await asyncio.gather(*(check(t) for t in traps.catalogue()))

    assert not [x for x in with_engine(job) if x[1]]


def test_traps_are_complete():
    all_traps = traps.catalogue()
    assert len({t["id"] for t in all_traps}) == len({t["fen"] for t in all_traps}) == len(all_traps)
    for t in all_traps:
        assert t["fall"][0]["uci"] != t["safe"][0]["uci"] and t["fall"][0]["note"] and t["lead"][-1]["uci"], t["id"]
        assert t["sign"] and t["habit"] and t["worth"], t["id"]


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
