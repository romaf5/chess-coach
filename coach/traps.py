"""Opening traps: progress, where they came up in your own games, and the mixed test."""

from __future__ import annotations

import random
from functools import lru_cache
from typing import Any

import chess

from . import db, openings
from .content.traps import TRAPS

SKILLS = ("avoid", "set")


def strip(moves: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [{k: m[k] for k in ("san", "uci", "note")} for m in moves]


@lru_cache(maxsize=1)
def catalogue() -> list[dict[str, Any]]:
    out = []
    for t in TRAPS:
        lead = openings.parse(t["lead"])
        bait = chess.Board(lead[-1]["fen"])
        out.append({
            **t, "fen": bait.fen(), "victim": "black" if t["setter"] == "white" else "white",
            "lead": strip(lead), "fall": strip(openings.parse(t["fall"], bait)), "safe": strip(openings.parse(t["safe"], bait)),
        })
    return out


@lru_cache(maxsize=1)
def landmarks() -> tuple[dict[str, str], dict[str, str]]:
    """Two maps from position to trap: the bait itself, and a point on the way there."""
    baits, near = {}, {}
    for t in catalogue():
        board, n = chess.Board(), len(t["lead"])
        for i, m in enumerate(t["lead"], 1):
            board.push_uci(m["uci"])
            if i == min(n - 1, max(3, n - 3)):
                near[t["id"]] = board.epd()
        baits[board.epd()] = t["id"]
    return baits, near


def near_line(line: dict[str, Any]) -> list[dict[str, str]]:
    """Traps that start the way an opening line does."""
    ucis = [m["uci"] for m in line["moves"]]
    return [
        {"id": t["id"], "name": t["name"]} for t in catalogue()
        if [m["uci"] for m in t["lead"][:5]] == ucis[: min(5, len(t["lead"]))]
    ]


def known(before: chess.Board, move: chess.Move) -> dict[str, Any] | None:
    """The trap this move falls into, if it is one of ours."""
    tid = landmarks()[0].get(before.epd())
    trap = next((t for t in catalogue() if t["id"] == tid), None)
    return trap if trap and trap["fall"][0]["uci"] == move.uci() else None


def in_games() -> tuple[dict[str, list[dict[str, Any]]], dict[str, int]]:
    """Traps that were on the board in your games, and how often you came close to falling for one."""
    baits, near = landmarks()
    traps = {t["id"]: t for t in catalogue()}
    met: dict[str, list[dict[str, Any]]] = {}
    close = dict.fromkeys(traps, 0)
    for g in openings.my_games():
        plies = g["plies"]
        seen = {epd for epd, _, _ in plies}
        for tid, t in traps.items():
            close[tid] += t["victim"] == g["color"] and near[tid] in seen
        for i, (epd, uci, san) in enumerate(plies):
            if tid := baits.get(epd):
                t = traps[tid]
                answer = plies[i + 1][1] if i + 1 < len(plies) else None
                met.setdefault(tid, []).append({
                    "game": g["game"], "ply": i, "played": san, "date": g["date"], "opponent": g["opponent"],
                    "skill": "avoid" if t["victim"] == g["color"] else "set",
                    "fell": uci == t["fall"][0]["uci"], "punished": answer == t["fall"][1]["uci"],
                })
    return met, close


def with_progress() -> list[dict[str, Any]]:
    steps, due = db.card_steps("trap"), set(db.due_cards("trap"))
    met, close = in_games()
    return [
        {
            **t, "met": met.get(t["id"], []), "close": close[t["id"]],
            "skills": {s: {"step": steps.get(f"{t['id']}/{s}"), "due": f"{t['id']}/{s}" in due} for s in SKILLS},
        }
        for t in catalogue()
    ]


def next_trap() -> dict[str, Any]:
    """Due first, then a new one from an opening you get, then whichever you know least."""
    traps = with_progress()
    for t in traps:
        if any(s["due"] for s in t["skills"].values()):
            return t
    fresh = [t for t in traps if t["skills"]["avoid"]["step"] is None]
    if fresh:
        return max(fresh, key=lambda t: (len(t["met"]), min(t["close"], 1)))  # ties keep the teaching order
    return min(traps, key=lambda t: sum(s["step"] or 0 for s in t["skills"].values()))


def result(ref: str, ok: bool, quiz: bool) -> float | None:
    """Schedule the next repetition. A right answer in the mixed test only counts when it was due."""
    tid, _, skill = ref.partition("/")
    if skill not in SKILLS or tid not in {t["id"] for t in catalogue()}:
        raise KeyError(ref)
    if not quiz:
        db.log("trap", ok)
    elif ok and ref not in db.due_cards("trap"):
        return None
    return db.schedule("trap", ref, ok)


def quiz() -> list[dict[str, Any]]:
    """Ten positions with no names on them: some are traps for you, some are chances, some are neither."""
    picked = random.sample(catalogue(), 7)
    items = []
    for i, t in enumerate(picked):
        spring = i >= 4
        moves = t["lead"] + (t["fall"][:1] if spring else [])
        items.append({
            "kind": "set" if spring else "avoid", "trap": t["id"], "name": t["name"], "moves": [m["uci"] for m in moves],
            "side": t["setter"] if spring else t["victim"], "answer": t["fall"][1] if spring else t["safe"][0],
            "bait": None if spring else t["fall"][0]["uci"], "habit": t["habit"],
        })
    special = set(landmarks()[0]) | {after_fall(t) for t in catalogue()}
    calm = []
    for course in openings.courses():
        for line in course["lines"]:
            for k in range(6, len(line["moves"])):
                before = chess.Board(line["moves"][k - 1]["fen"])
                if before.turn == (line["side"] == "white") and before.epd() not in special:
                    calm.append((line, k))
    for line, k in random.sample(calm, 3):
        items.append({
            "kind": "calm", "trap": None, "name": line["name"], "moves": [m["uci"] for m in line["moves"][:k]],
            "side": line["side"], "answer": strip([line["moves"][k]])[0], "bait": None, "habit": "",
        })
    random.shuffle(items)
    return items


def after_fall(t: dict[str, Any]) -> str:
    board = chess.Board(t["fen"])
    board.push_uci(t["fall"][0]["uci"])
    return board.epd()
