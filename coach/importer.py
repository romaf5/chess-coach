"""Fetches public games from chess.com or Lichess (no login needed)."""

from __future__ import annotations

import io
import re
import time
from datetime import datetime, timezone
from typing import Any

import chess.pgn
import httpx

from . import book, config, db


class ImportProblem(Exception):
    pass


def outcome(result: str, color: str) -> str:
    if result == "1/2-1/2":
        return "draw"
    return "win" if result == ("1-0" if color == "white" else "0-1") else "loss"


def to_int(text: str | None) -> int | None:
    return int(text) if text and text.isdigit() else None


def store(pgn: str, source: str, source_id: str, color: str, speed: str = "", played: float | None = None) -> int | None:
    """Save one game; returns its id, or None if we already have it or it is not standard chess."""
    game = chess.pgn.read_game(io.StringIO(pgn))
    if game is None or game.headers.get("Variant", "Standard") not in ("Standard", "From Position"):
        return None
    h = game.headers
    if played is None:
        stamp = f"{h.get('UTCDate', h.get('Date', ''))} {h.get('UTCTime', '12:00:00')}"
        try:
            played = datetime.strptime(stamp, "%Y.%m.%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            played = time.time()
    board, boards = game.board(), []
    for m in game.mainline_moves():
        board.push(m)
        boards.append(board.copy())
    if len(boards) < 4 and source != "coach":
        return None
    result = h.get("Result", "*")
    elo = {"white": to_int(h.get("WhiteElo")), "black": to_int(h.get("BlackElo"))}
    other = "black" if color == "white" else "white"
    with db.connect() as con:
        cur = con.execute(
            "INSERT OR IGNORE INTO games(source, source_id, pgn, white, black, color, result, outcome,"
            " my_rating, opp_rating, speed, played, opening) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (source, source_id, pgn, h.get("White", "White"), h.get("Black", "Black"), color, result,
             outcome(result, color) if result != "*" else "unfinished", elo[color], elo[other], speed,
             played, book.opening_of(boards)),
        )
        return cur.lastrowid if cur.rowcount else None


async def chesscom(user: str, limit: int) -> int:
    headers = {"User-Agent": config.USER_AGENT}
    async with httpx.AsyncClient(timeout=30, headers=headers, follow_redirects=True) as http:
        r = await http.get(f"https://api.chess.com/pub/player/{user.lower()}/games/archives")
        if r.status_code == 404:
            raise ImportProblem(f"chess.com has no player called “{user}”. Check the spelling.")
        r.raise_for_status()
        added = seen = 0
        for url in reversed(r.json().get("archives", [])):
            month = await http.get(url)
            month.raise_for_status()
            for g in reversed(month.json().get("games", [])):
                if g.get("rules") != "chess" or not g.get("pgn"):
                    continue
                color = "white" if g["white"]["username"].lower() == user.lower() else "black"
                if store(g["pgn"], "chess.com", g["url"], color, g.get("time_class", ""), g.get("end_time")):
                    added += 1
                seen += 1
                if seen >= limit:
                    return added
    return added


async def lichess(user: str, limit: int) -> int:
    async with httpx.AsyncClient(timeout=60, headers={"User-Agent": config.USER_AGENT}) as http:
        r = await http.get(
            f"https://lichess.org/api/games/user/{user}",
            params={"max": limit, "clocks": "true", "perfType": "blitz,rapid,classical,correspondence"},
            headers={"Accept": "application/x-chess-pgn"},
        )
        if r.status_code == 404:
            raise ImportProblem(f"Lichess has no player called “{user}”. Check the spelling.")
        r.raise_for_status()
    added = 0
    for pgn in re.split(r"\n\n\n+", r.text.strip()):
        h = chess.pgn.read_headers(io.StringIO(pgn))
        if h is None:
            continue
        color = "white" if h.get("White", "").lower() == user.lower() else "black"
        speed = next((s for s in ("blitz", "rapid", "classical", "correspondence") if s in h.get("Event", "").lower()), "")
        if store(pgn, "lichess", h.get("Site", pgn[:80]), color, speed):
            added += 1
    return added


def summary_row(row: Any) -> dict[str, Any]:
    d = {k: row[k] for k in ("id", "source", "white", "black", "color", "result", "outcome", "my_rating",
                             "opp_rating", "speed", "opening", "accuracy")}
    d["date"] = db.when(row["played"])
    d["reviewed"] = row["review"] is not None
    d["url"] = row["source_id"] if row["source_id"].startswith("http") else None
    return d
