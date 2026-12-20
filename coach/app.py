"""HTTP API and static files. Start with ./run.sh or: python -m coach.app"""

from __future__ import annotations

import argparse
import asyncio
import json
import platform
import socket
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

import chess
import chess.pgn
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import book, bot, config, db, endgame, importer, openings, plan, puzzles, trainers, traps
from .content.classics import CLASSICS
from .content.lessons import LESSONS
from .engine import pool
from .explain import CATEGORIES, THEMES, as_if_to_move, describe, hint, line_san, scan
from .judge import judge
from .review import parse_pgn, review


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    db.init()
    if not config.PUZZLE_DB.exists():
        raise RuntimeError("Puzzles are missing. Run: python -m coach.setup_data")
    await pool.start()
    await asyncio.to_thread(book.names)
    await asyncio.to_thread(puzzles.daily, db.today())  # the first page shows it, so have it ready
    yield
    await pool.stop()


app = FastAPI(title="Chess Coach", lifespan=lifespan)


@app.exception_handler(ValueError)
async def bad_value(_: Request, exc: ValueError) -> Response:
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(KeyError)
async def missing(_: Request, exc: KeyError) -> Response:
    return JSONResponse({"detail": f"Not found: {exc}"}, status_code=404)


def found(value: Any, what: str = "position") -> Any:
    if value is None:
        raise HTTPException(503, f"Could not find a fitting {what} right now. Try again.")
    return value


class Moves(BaseModel):
    start: str = chess.STARTING_FEN
    moves: list[str] = Field(default=[], max_length=600)

    def board(self) -> chess.Board:
        board = chess.Board(self.start)
        if not board.is_valid():
            raise ValueError("That position is not legal.")
        for uci in self.moves:
            move = chess.Move.from_uci(uci)
            if move not in board.legal_moves:
                raise ValueError(f"Illegal move: {uci}")
            board.push(move)
        return board


# --- Home, settings, progress ---------------------------------------------------------


@app.get("/api/home")
def home() -> dict[str, Any]:
    return {
        **plan.today_plan(), "streak": db.day_streak(), "rating": round(db.rating()), "settings": db.settings(),
        "due": {k: len(db.due_cards(k)) for k in ("puzzle", "mistake", "opening", "punish", "trap")}, "bests": db.bests(),
    }


@app.get("/api/progress")
def progress() -> dict[str, Any]:
    return plan.progress()


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    return db.settings()


class Settings(BaseModel):
    level: int | None = Field(None, ge=100, le=3000)
    minutes: int | None = Field(None, ge=10, le=180)
    chesscom: str | None = Field(None, max_length=40)
    lichess: str | None = Field(None, max_length=40)
    sound: bool | None = None
    theme: str | None = Field(None, pattern="^(auto|light|dark)$")
    festive: str | None = Field(None, pattern="^(auto|on|off)$")
    configured: bool | None = None


@app.post("/api/settings")
def set_settings(s: Settings) -> dict[str, Any]:
    return db.save_settings(s.model_dump(exclude_none=True))


# --- Puzzles --------------------------------------------------------------------------


@app.get("/api/puzzles/themes")
def themes() -> dict[str, Any]:
    stats = {s["id"]: s for s in puzzles.theme_stats()}
    return {
        "core": puzzles.CORE, "focus": puzzles.focus_theme(),
        "themes": [{"id": k, "name": n, "about": a, **{x: stats.get(k, {}).get(x) for x in ("n", "solved", "edge")}} for k, (n, a) in THEMES.items()],
    }


@app.get("/api/puzzles/next")
def next_puzzle(theme: str | None = None, shift: int = 0) -> dict[str, Any]:
    if theme and theme not in THEMES:
        raise KeyError(theme)
    return found(puzzles.next_rated(theme, max(-600, min(600, shift))), "puzzle")


@app.get("/api/puzzles/daily")
def daily() -> dict[str, Any]:
    return {**puzzles.daily(db.today()), "done": db.today() in db.done("daily")}


@app.get("/api/puzzles/ladder/{mode}")
def ladder(mode: str) -> list[dict[str, Any]]:
    return puzzles.ladder(500, 25, 70) if mode == "streak" else puzzles.ladder(450, 22, 80)


@app.get("/api/puzzles/review")
def review_queue() -> dict[str, Any]:
    """Failed puzzles and your own game mistakes that are due again."""
    items: list[dict[str, Any]] = []
    for ref in db.due_cards("puzzle")[:30]:
        if p := puzzles.get(int(ref)):
            items.append({"kind": "puzzle", **p})
    with db.connect() as con:
        for ref in db.due_cards("mistake")[:30]:
            m = con.execute("SELECT * FROM mistakes WHERE id=?", (int(ref),)).fetchone()
            if m:
                items.append({"kind": "mistake", **mistake_dict(m)})
    return {"items": items}


class PuzzleResult(BaseModel):
    solved: bool
    ms: int = Field(0, ge=0)
    mode: str = Field("rated", pattern="^(rated|theme|review|rush|streak|daily|set|visualize|lesson)$")
    hinted: bool = False


@app.post("/api/puzzles/{pid}/result")
def puzzle_result(pid: int, r: PuzzleResult) -> dict[str, Any]:
    if r.mode == "daily":
        db.mark_done("daily", db.today())
    return puzzles.record(pid, r.solved, r.ms, r.mode, r.hinted)


@app.get("/api/puzzles/{pid}/explain")
def puzzle_explain(pid: int) -> dict[str, Any]:
    p = found(puzzles.get(pid), "puzzle")
    return {"steps": puzzles.walkthrough(p), "themes": [{**t, "about": THEMES[t["id"]][1]} for t in p["themes"]]}


class Run(BaseModel):
    mode: str = Field(pattern="^(rush3|rush5|survival|streak|coords|loose|checks|knight|traps)$")
    score: int = Field(ge=0)


@app.post("/api/runs")
def add_run(r: Run) -> dict[str, Any]:
    db.log("trap" if r.mode == "traps" else "vision" if r.mode in ("coords", "loose", "checks", "knight") else "rush")
    return db.add_run(r.mode, r.score)


@app.get("/api/sets")
def sets() -> list[dict[str, Any]]:
    return puzzles.list_sets()


class NewSet(BaseModel):
    size: int = Field(50, ge=10, le=300)


@app.post("/api/sets")
def new_set(s: NewSet) -> dict[str, int]:
    return {"id": puzzles.create_set(s.size)}


@app.delete("/api/sets/{sid}")
def delete_set(sid: int) -> dict[str, bool]:
    with db.connect() as con:
        con.execute("DELETE FROM sets WHERE id=?", (sid,))
    return {"ok": True}


@app.get("/api/sets/{sid}/next")
def set_next(sid: int) -> dict[str, Any]:
    return puzzles.set_next(sid)


class SetResult(BaseModel):
    pid: int
    solved: bool
    ms: int = Field(0, ge=0)


@app.post("/api/sets/{sid}/result")
def set_result(sid: int, r: SetResult) -> dict[str, Any]:
    return puzzles.set_result(sid, r.pid, r.solved, r.ms)


# --- Trainers and vision --------------------------------------------------------------


@app.get("/api/trainers/blunder")
async def blunder() -> dict[str, Any]:
    return found(await trainers.blunder())


class Outcome(BaseModel):
    ok: bool
    pid: int | None = None


@app.post("/api/trainers/{kind}/result")
def trainer_result(kind: str, r: Outcome) -> dict[str, bool]:
    if kind not in ("blunder", "visualize", "finish", "classic"):
        raise KeyError(kind)
    db.log(kind, r.ok)
    return {"ok": True}


@app.get("/api/trainers/finish")
async def finish_the_win() -> dict[str, Any]:
    return found(await trainers.winning_position())


@app.get("/api/trainers/visualize")
def visualize(hidden: int = 1) -> dict[str, Any]:
    hidden = 3 if hidden >= 3 else 1
    return found(next((v for _ in range(12) if (v := trainers.visualize(hidden))), None), "puzzle")


@app.get("/api/vision/{kind}")
def vision(kind: str) -> dict[str, Any]:
    if kind not in ("loose", "checks"):
        raise KeyError(kind)
    return found(next((v for _ in range(5) if (v := trainers.vision(kind))), None))


# --- Playing with the coach -----------------------------------------------------------


@app.post("/api/play/judge")
async def play_judge(m: Moves) -> dict[str, Any]:
    if not m.moves:
        raise ValueError("No move to judge.")
    return await judge(m.board())


class BotMove(Moves):
    elo: int = Field(900, ge=300, le=2600)


@app.post("/api/play/reply")
async def play_reply(m: BotMove) -> dict[str, Any]:
    board = m.board()
    if board.is_game_over():
        return {"move": None}
    move = await bot.choose(board, m.elo)
    board.push(move)
    return {"move": move.uci(), "opening": book.name_of(board)}


@app.post("/api/play/hint")
async def play_hint(m: Moves) -> dict[str, Any]:
    board = m.board()
    lines = await pool.analyse(board, depth=15, seconds=1)
    if not lines or not lines[0].pv:
        raise ValueError("The game is over.")
    return {"hints": hint(board, lines[0]), "best": lines[0].pv[0].uci()}


@app.post("/api/play/threat")
async def play_threat(m: Moves) -> dict[str, Any]:
    """What the opponent would do if it were their move now."""
    board = m.board()
    if board.is_check():
        return {"text": "You are in check. Deal with that first.", "move": None}
    flipped = as_if_to_move(board, not board.turn)
    if flipped is None or not any(flipped.legal_moves):
        return {"text": "No threat right now.", "move": None}
    now, then = await asyncio.gather(pool.analyse(board, depth=13, seconds=1), pool.analyse(flipped, depth=13, seconds=1))
    them = not board.turn
    gain = then[0].win(them) - now[0].win(them)
    move = then[0].pv[0]
    san = flipped.san(move)
    if gain < 12:
        return {"text": f"Nothing urgent. The most they would like to do is {san}.", "move": None}
    idea = describe(flipped, move, then[0].pv)
    if idea.kind == "quiet":
        return {"text": f"Nothing is hanging, but they would love to play {san}. It {idea.text}.", "move": move.uci()}
    return {"text": f"They threaten {san}, which {idea.text}.", "move": move.uci()}


@app.post("/api/scan")
def scan_position(m: Moves) -> dict[str, Any]:
    return scan(m.board())


class Finished(Moves):
    color: str = Field(pattern="^(white|black)$")
    elo: int
    result: str = Field(pattern=r"^(1-0|0-1|1/2-1/2|\*)$")


@app.post("/api/play/finish")
def play_finish(m: Finished) -> dict[str, Any]:
    """Keep a finished bot game so it can be reviewed like any other."""
    board = m.board()
    if len(m.moves) < 2:  # resigned before it began: nothing to review, and it is no training either
        return {"id": None}
    game = chess.pgn.Game.from_board(board)
    you, them = str(db.settings()["level"]), str(m.elo)
    game.headers.update({
        "Event": "Coached game", "Site": "Chess Coach", "Date": db.today().replace("-", "."), "Result": m.result,
        "White": "You" if m.color == "white" else f"Bot {them}", "Black": "You" if m.color == "black" else f"Bot {them}",
        "WhiteElo": you if m.color == "white" else them, "BlackElo": you if m.color == "black" else them,
    })
    db.log("game", m.result == ("1-0" if m.color == "white" else "0-1"))
    gid = importer.store(str(game), "coach", f"coach-{uuid.uuid4()}", m.color, "bot", time.time())
    return {"id": gid}


# --- Analysis board -------------------------------------------------------------------


class Analyse(Moves):
    depth: int = Field(18, ge=6, le=24)
    lines: int = Field(3, ge=1, le=5)


@app.post("/api/analyse")
async def analyse(a: Analyse) -> dict[str, Any]:
    board = a.board()
    lines = await pool.analyse(board, depth=a.depth, multipv=a.lines, seconds=3)
    return {
        "lines": [
            {"cp": l.cp, "mate": l.mate, "depth": l.depth, "san": line_san(board, l.pv, 8), "moves": [m.uci() for m in l.pv[:8]],
             "idea": f"{board.san(l.pv[0])} {describe(board, l.pv[0], l.pv).text}."}
            for l in lines if l.pv
        ],
        "opening": book.name_of(board), "scan": scan(board) if not board.is_game_over() else None,
        "verdict": pool.verdict(board), "over": board.result() if board.is_game_over() else None,
        "win": round(lines[0].win(chess.WHITE), 1) if lines else 50,
    }


class Pgn(BaseModel):
    pgn: str = Field(max_length=200_000)
    color: str = Field("white", pattern="^(white|black)$")


@app.post("/api/analyse/load")
def load(p: Pgn) -> dict[str, Any]:
    """Accepts a FEN or a PGN."""
    text = p.pgn.strip()
    try:
        return {"start": chess.Board(text).fen(), "moves": []}
    except ValueError:
        game = parse_pgn(text)
        return {"start": game.board().fen(), "moves": [m.uci() for m in game.mainline_moves()]}


# --- Games and review -----------------------------------------------------------------


def mistake_dict(m: Any) -> dict[str, Any]:
    return {
        "mid": m["id"], "game_id": m["game_id"], "ply": m["ply"], "fen": m["fen"], "played": m["played"], "best": m["best"],
        "accept": json.loads(m["accept"]), "category": CATEGORIES[m["category"]], "text": m["text"],
    }


@app.get("/api/games")
def games() -> list[dict[str, Any]]:
    with db.connect() as con:
        return [importer.summary_row(r) for r in con.execute("SELECT * FROM games ORDER BY played DESC LIMIT 300")]


class Import(BaseModel):
    site: str = Field(pattern="^(chess.com|lichess)$")
    user: str = Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    limit: int = Field(20, ge=1, le=200)


@app.post("/api/games/import")
async def import_games(i: Import) -> dict[str, int]:
    try:
        added = await (importer.chesscom if i.site == "chess.com" else importer.lichess)(i.user, i.limit)
    except importer.ImportProblem as e:
        raise HTTPException(404, str(e)) from e
    except httpx.HTTPError as e:
        raise HTTPException(502, f"{i.site} did not answer. Try again in a minute.") from e
    db.save_settings({"chesscom" if i.site == "chess.com" else "lichess": i.user})
    return {"added": added}


@app.post("/api/games/paste")
def paste_game(p: Pgn) -> dict[str, int]:
    parse_pgn(p.pgn)
    gid = importer.store(p.pgn, "pasted", f"pasted-{uuid.uuid4()}", p.color)
    if gid is None:
        raise ValueError("That game is too short or not standard chess.")
    return {"id": gid}


@app.delete("/api/games/{gid}")
def delete_game(gid: int) -> dict[str, bool]:
    with db.connect() as con:
        con.execute("DELETE FROM games WHERE id=?", (gid,))
    return {"ok": True}


def game_row(gid: int) -> Any:
    with db.connect() as con:
        row = con.execute("SELECT * FROM games WHERE id=?", (gid,)).fetchone()
    if row is None:
        raise KeyError(f"game {gid}")
    return row


reviewing: dict[int, asyncio.Lock] = {}
review_progress: dict[int, tuple[int, int]] = {}


@app.get("/api/games/{gid}/progress")
def get_review_progress(gid: int) -> dict[str, int]:
    done, total = review_progress.get(gid, (0, 0))
    return {"done": done, "total": total}


@app.post("/api/games/{gid}/review")
async def review_game(gid: int) -> dict[str, Any]:
    """Full analysis. The result is stored, so the second visit is instant."""
    async with reviewing.setdefault(gid, asyncio.Lock()):
        row = game_row(gid)
        if row["review"]:
            return {**importer.summary_row(row), **json.loads(row["review"])}
        try:
            report = await review(
                parse_pgn(row["pgn"]), chess.WHITE if row["color"] == "white" else chess.BLACK,
                lambda done, total: review_progress.__setitem__(gid, (done, total)),
            )
        finally:
            review_progress.pop(gid, None)
        found_mistakes = report.pop("mistakes")
        ids = []
        with db.connect() as con:
            con.execute("UPDATE games SET review=?, accuracy=? WHERE id=?", (json.dumps(report), report["accuracy"]["me"], gid))
            for m in found_mistakes:
                cur = con.execute(
                    "INSERT INTO mistakes(game_id, ply, fen, played, best, accept, category, phase, loss, text, seconds) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (gid, m["ply"], m["fen"], m["played"], m["best"], json.dumps(m["accept"]), m["category"], m["phase"], m["loss"], m["text"], m["seconds"]),
                )
                ids.append(cur.lastrowid)
            con.executemany("INSERT OR IGNORE INTO cards VALUES('mistake',?,?,0,0)", [(str(i), time.time()) for i in ids])
        db.log("gamereview")
        return {**importer.summary_row(game_row(gid)), **report}


@app.get("/api/games/{gid}/mistakes")
def game_mistakes(gid: int) -> list[dict[str, Any]]:
    with db.connect() as con:
        return [mistake_dict(m) for m in con.execute("SELECT * FROM mistakes WHERE game_id=? ORDER BY ply", (gid,))]


@app.post("/api/mistakes/{mid}/result")
def mistake_result(mid: int, r: Outcome) -> dict[str, bool]:
    db.schedule("mistake", str(mid), r.ok)
    db.log("review", r.ok)
    return {"ok": True}


# --- Openings, traps, endgames, lessons, classics --------------------------------------------


@app.get("/api/openings")
def list_openings() -> list[dict[str, Any]]:
    return openings.with_progress()


class Result(BaseModel):
    ref: str
    ok: bool


class LineResult(Result):
    skill: str = Field("opening", pattern="^(opening|punish)$")  # from memory, or punishing mistakes


@app.post("/api/openings/result")
def opening_result(r: LineResult) -> dict[str, Any]:
    if r.ref not in {l["ref"] for c in openings.courses() for l in c["lines"]}:
        raise KeyError(r.ref)
    due = db.schedule(r.skill, r.ref, r.ok)
    db.log("opening", r.ok)
    return {"due": db.when(due)}


@app.get("/api/traps")
def list_traps() -> dict[str, Any]:
    return {"traps": traps.with_progress(), "next": traps.next_trap()["id"], "best": db.bests().get("traps")}


@app.get("/api/traps/quiz")
def trap_quiz() -> list[dict[str, Any]]:
    return traps.quiz()


class TrapResult(Result):
    quiz: bool = False


@app.post("/api/traps/result")
def trap_result(r: TrapResult) -> dict[str, Any]:
    due = traps.result(r.ref, r.ok, r.quiz)
    return {"due": db.when(due) if due else None}


@app.get("/api/endgames")
def list_endgames() -> list[dict[str, Any]]:
    return endgame.catalogue()


@app.get("/api/endgames/{drill}")
def start_endgame(drill: str) -> dict[str, Any]:
    return endgame.start(drill)


class EndgameStep(Moves):
    insist: bool = False


@app.post("/api/endgames/{drill}/step")
async def endgame_step(drill: str, s: EndgameStep) -> dict[str, Any]:
    s.board()
    return await endgame.step(drill, s.start, s.moves, s.insist)


@app.get("/api/lessons")
def lessons() -> dict[str, Any]:
    done = db.done("lesson")
    return {"lessons": [{**l, "done": l["id"] in done} for l in LESSONS], "themes": {k: v[0] for k, v in THEMES.items()}}


@app.post("/api/lessons/{lid}/done")
def lesson_done(lid: str) -> dict[str, bool]:
    if lid not in {l["id"] for l in LESSONS}:
        raise KeyError(lid)
    db.mark_done("lesson", lid)
    db.log("lesson")
    return {"ok": True}


@app.get("/api/classics")
def classics() -> list[dict[str, Any]]:
    out = []
    for c in CLASSICS:
        game = parse_pgn(c["pgn"])
        board, moves = game.board(), []
        for m in game.mainline_moves():
            moves.append({"san": board.san(m), "uci": m.uci()})
            board.push(m)
        out.append({**{k: v for k, v in c.items() if k != "pgn"}, "moves": moves})
    return out


# --- Pages ----------------------------------------------------------------------------


@app.middleware("http")
async def fresh_files(request: Request, call_next: Any) -> Response:
    response = await call_next(request)
    if not request.url.path.startswith("/vendor/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/")
def index() -> FileResponse:
    return FileResponse(config.WEB / "index.html")


app.mount("/", StaticFiles(directory=config.WEB), name="web")


def phone_address(port: int) -> str:
    """Where a phone on the same Wi-Fi finds this computer."""
    if "microsoft" in platform.release().lower():
        return "Windows keeps WSL behind its own address, so run tools/phone.sh"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))  # sends nothing, only picks the network this computer uses
        except OSError:
            return "this computer is not connected to a network"
        return f"http://{s.getsockname()[0]}:{port}"


def main() -> None:
    import uvicorn

    args = argparse.ArgumentParser(description="Chess Coach")
    args.add_argument("--port", type=int, default=8000)
    args.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to reach it from your phone")
    a = args.parse_args()
    print(f"\n  Chess Coach is ready: http://localhost:{a.port}")
    if a.host == "0.0.0.0":
        print(f"  On your phone: {phone_address(a.port)}")
    print(flush=True)
    uvicorn.run(app, host=a.host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
