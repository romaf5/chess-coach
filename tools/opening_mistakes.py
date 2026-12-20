"""Finds likely mistakes by the other side in every opening line and writes coach/content/mistakes.json.

Run after changing the openings:  .venv/bin/python tools/opening_mistakes.py

A likely mistake is a move that looks natural (it captures, attacks, checks or develops) but loses
material or gets mated. Only mistakes with one clear answer are kept, and none that simply
give away the piece that moved.
"""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import chess

from coach import openings
from coach.engine import pool
from coach.explain import VALUE, material
from coach.judge import punishment

OUT = Path(__file__).resolve().parent.parent / "coach" / "content" / "mistakes.json"
PER_LINE = 3


def natural(board: chess.Board, move: chess.Move) -> float:
    """How much a move looks like something a club beginner would play."""
    me, piece = board.turn, board.piece_type_at(move.from_square)
    file, rank = chess.square_file(move.to_square), chess.square_rank(move.to_square)
    home = 0 if me else 7
    score = 3.0 * board.is_capture(move) + 1.5 * board.gives_check(move) + 3 * board.is_castling(move)
    after = board.copy(stack=False)
    after.push(move)
    hits = [t for t in after.attacks(move.to_square) if after.color_at(t) == (not me)]
    if any(VALUE[after.piece_type_at(t)] > VALUE[piece] or not after.is_attacked_by(not me, t) for t in hits):
        score += 2
    if piece in (chess.KNIGHT, chess.BISHOP):
        score += 2 if chess.square_rank(move.from_square) == home else 0
        score -= 2 * (file in (0, 7)) + 2 * (rank == home)
    elif piece == chess.PAWN:
        score += 1.5 if file in (2, 3, 4) else 1 if file in (0, 7) and rank in (2, 5) else 0
    elif piece == chess.QUEEN:
        score += 0.5
    else:
        score -= 0 if board.is_castling(move) else 3
    return score


async def mistakes_at(board: chess.Board, book_uci: str, ply: int) -> list[dict]:
    them = board.turn
    lines = await pool.analyse(board, depth=12, multipv=board.legal_moves.count(), seconds=6)
    best, found = lines[0], []
    for line in lines[1:]:
        move, look = line.pv[0], natural(board, line.pv[0])
        if move.uci() == book_uci or look < 1.5 or best.win(them) - line.win(them) < 10:
            continue
        after = board.copy()
        after.push(move)
        (deep,), replies = await asyncio.gather(
            pool.analyse(board, depth=18, seconds=6), pool.analyse(after, depth=18, multipv=2, seconds=6))
        if not replies or not replies[0].pv:
            continue
        reply = replies[0]
        if reply.pv[0].to_square == move.to_square:  # just giving a piece away needs no lesson
            continue
        drop = deep.win(them) - reply.win(them)
        only = reply.win(not them) - replies[1].win(not them) if len(replies) > 1 else 100
        if drop < 10 or only < 4:  # a real mistake with one clear answer
            continue
        p = punishment(board, move, reply)
        end = after.copy(stack=False)
        for s in p["steps"]:
            end.push_uci(s["uci"])
        prize = 9 if p["mate"] else material(board, them) - material(end, them)
        if prize < 1:
            continue
        found.append({
            "ply": ply, "uci": move.uci(), "san": board.san(move),
            "score": look * 5 + min(prize, 5) * 3 + min(only, 30) / 3 - len(p["steps"]), **p,
        })
    return found


async def main() -> None:
    await pool.start()
    out, seen = {}, set()

    async def line_mistakes(line: dict) -> tuple[str, list[dict]]:
        board, jobs = chess.Board(), []
        for ply, m in enumerate(line["moves"]):
            if board.turn != (line["side"] == "white") and ply >= 2:
                jobs.append(mistakes_at(board.copy(), m["uci"], ply))
            board.push_uci(m["uci"])
        return line["ref"], [x for found in await asyncio.gather(*jobs) for x in found]

    lines = [l for c in openings.courses() for l in c["lines"]]
    for ref, found in await asyncio.gather(*(line_mistakes(l) for l in lines)):
        line = next(l for l in lines if l["ref"] == ref)
        kept: list[dict] = []
        for x in sorted(found, key=lambda x: -x["score"]):
            key = (line["moves"][x["ply"] - 1]["fen"], x["uci"])
            # Different moments and different first answers, and nothing another line already teaches.
            if key in seen or any(k["ply"] == x["ply"] or k["steps"][0]["uci"] == x["steps"][0]["uci"] for k in kept):
                continue
            seen.add(key)
            kept.append(x)
            if len(kept) == PER_LINE:
                break
        out[ref] = [{k: v for k, v in x.items() if k != "score"} for x in sorted(kept, key=lambda x: x["ply"])]
    await pool.stop()
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"{sum(map(len, out.values()))} mistakes in {len(out)} lines")
    for ref, found in out.items():
        print(ref)
        for x in found:
            n = x["ply"]
            print(f"   {n // 2 + 1}{'.' if n % 2 == 0 else '...'}{x['san']} -> " + " ".join(s["san"] for s in x["steps"]) + f"  [{x['cost'] or '-'}{', mate' if x['mate'] else ''}]  {x['steps'][0]['text']}")


if __name__ == "__main__":
    asyncio.run(main())
