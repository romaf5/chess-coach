import time

import chess
import chess.engine
import pytest
from fastapi.testclient import TestClient

from coach import bot, db, puzzles
from coach.app import app
from coach.engine import Line, win_percent
from coach.explain import capture_gain, explain_mistake, loose, tactics
from coach.review import game_accuracy


@pytest.fixture(scope="module")
def web():
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize(
    "fen, move, kind",
    [
        ("r3k3/6p1/8/3N4/8/8/6P1/4K3 w - - 0 1", "d5c7", "fork"),
        ("6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1", "a1a8", "backRankMate"),
        ("6rk/6pp/8/6N1/8/8/5PPP/6K1 w - - 0 1", "g5f7", "smotheredMate"),
        ("3qk3/8/8/4N3/8/8/4R3/4K3 w - - 0 1", "e5c6", "discoveredAttack"),
        ("7r/8/8/4k3/8/8/6P1/2B1K3 w - - 0 1", "c1b2", "skewer"),
        ("4k3/8/8/4n3/8/8/3P4/4K2R w - - 0 1", "h1h5", None),
        ("4k3/8/2n5/8/8/8/6B1/4K3 w - - 0 1", "g2c6", "hangingPiece"),
    ],
)
def test_tactics(fen, move, kind):
    kinds = [i.kind for i in tactics(chess.Board(fen), chess.Move.from_uci(move))]
    assert kind in kinds if kind else "fork" not in kinds


def test_exchanges_count_recaptures():
    board = chess.Board("4k3/8/3p4/4n3/8/5N2/8/4K3 w - - 0 1")
    assert capture_gain(board, chess.Move.from_uci("f3e5")) == 0  # knight for knight
    board = chess.Board("4k3/8/3p4/4p3/8/5N2/8/4K3 w - - 0 1")
    assert capture_gain(board, chess.Move.from_uci("f3e5")) == -2  # knight for a pawn
    assert loose(chess.Board("4k3/8/8/4n3/8/5N2/8/4K3 w - - 0 1"), chess.BLACK) == [(chess.E5, 3)]


def line(cp, *moves, mate=None):
    return Line(cp, mate, [chess.Move.from_uci(m) for m in moves], 10)


def test_explains_a_hung_queen():
    board = chess.Board("rnbqkbnr/ppp1pppp/8/3p4/6Q1/4P3/PPPP1PPP/RNB1KBNR w KQkq - 0 3")
    told = explain_mistake(board, chess.Move.from_uci("g4g7"), line(0, "g4f3"), line(-900, "f8g7"))
    assert told["category"] == "hung_piece" and "Bxg7" in told["why"]


def test_an_even_trade_is_not_a_hung_piece():
    board = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/4p3/4P3/2N2N2/PPPP1PPP/R1BQKB1R w KQkq - 0 4")
    board.push_san("Bb5"); board.push_san("a6")
    told = explain_mistake(board, chess.Move.from_uci("b5c6"), line(40, "b5a4"), line(-20, "d7c6"))
    assert told["category"] != "hung_piece"


def test_accuracy_and_win_curve():
    assert win_percent(0) == 50 and win_percent(300) > 70 and win_percent(-100_000) < 1
    assert game_accuracy([0, 0, 0], [50] * 7) == pytest.approx(100, abs=.5)
    assert game_accuracy([40, 0, 30], [50, 10, 50, 50, 50, 20, 50]) < 70


def test_bot_settings_get_stronger_with_rating():
    levels = [bot.params(e) for e in range(400, 1320, 50)]
    assert all(a[0] >= b[0] and a[1] >= b[1] for a, b in zip(levels, levels[1:]))


def test_spaced_repetition_grows_and_resets():
    db.init()
    day = 86400
    gaps = [round((db.schedule("t", "x", True) - time.time()) / day) for _ in range(3)]
    assert gaps == [1, 3, 7]
    assert db.schedule("t", "x", False) - time.time() < 3600
    assert round((db.schedule("t", "x", True) - time.time()) / day) == 1


def test_rating_moves_with_results(web):
    p = web.get("/api/puzzles/next").json()
    up = web.post(f"/api/puzzles/{p['id']}/result", json={"solved": True, "ms": 5000}).json()
    assert up["rating"] > up["before"]
    hinted = web.post(f"/api/puzzles/{p['id']}/result", json={"solved": True, "hinted": True}).json()
    assert hinted["change"] == 0
    down = web.post(f"/api/puzzles/{p['id']}/result", json={"solved": False}).json()
    assert down["rating"] < down["before"]
    assert str(p["id"]) in db.card_steps("puzzle")


def test_rush_gets_harder():
    ratings = [p["rating"] for p in puzzles.ladder(450, 22, 60)]
    assert len(ratings) == 60 and sum(ratings[:10]) / 10 < 650 < sum(ratings[-10:]) / 10


def test_blunder_trainer_is_fair(web):
    d = web.get("/api/trainers/blunder").json()
    assert sorted(o["blunder"] for o in d["options"]) == [False, True]


def test_coach_catches_scholars_mate(web):
    moves = ["e2e4", "e7e5", "d1h5", "b8c6", "f1c4", "g8f6"]
    r = web.post("/api/play/judge", json={"moves": moves}).json()
    assert r["label"] == "blunder" and r["category"] == "allowed_mate" and "Qxf7#" in r["why"]


def test_endgame_notices_a_lost_win(web):
    start = "4k3/8/4K3/4P3/8/8/8/8 w - - 0 1"
    r = web.post("/api/endgames/opposition-win/step", json={"start": start, "moves": ["e6f5"]}).json()
    assert r["status"] == "slipped" and r["better"] in ("Kd6", "Kf6")


def test_game_review_creates_practice(web):
    pgn = "1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0"
    gid = web.post("/api/games/paste", json={"pgn": pgn, "color": "black"}).json()["id"]
    r = web.post(f"/api/games/{gid}/review", json={}).json()
    assert r["counts"]["me"]["blunder"] == 1 and "turning point" in r["takeaways"][0]
    assert web.get(f"/api/games/{gid}/mistakes").json()[0]["played"] == "g8f6"
    assert any(i["kind"] == "mistake" for i in web.get("/api/puzzles/review").json()["items"])


@pytest.mark.parametrize("path, body", [
    ("/api/play/judge", {"moves": ["e2e5"]}), ("/api/analyse", {"start": "nonsense"}), ("/api/games/paste", {"pgn": "hello"}),
])
def test_bad_input_gets_a_clear_answer(web, path, body):
    r = web.post(path, json=body)
    assert r.status_code == 400 and r.json()["detail"]
