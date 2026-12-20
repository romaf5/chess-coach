import time

import chess
import chess.engine
import pytest
from fastapi.testclient import TestClient

from coach import bot, db, plan, puzzles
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


def test_a_wrong_move_shows_its_punishment(web):
    def judge(moves):
        board = chess.Board()
        for san in moves.split():
            board.push_san(san)
        return web.post("/api/play/judge", json={"moves": [m.uci() for m in board.move_stack]}).json()

    v = judge("e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 Nxe5")
    assert [s["san"] for s in v["punishment"]["steps"]] == ["Nxe5"] and v["punishment"]["cost"] == "a knight for a pawn"
    v = judge("e4 e5 Bc4 Nc6 Qh5 Nf6")
    assert v["punishment"]["mate"] and v["trap"]["id"] == "scholars-mate"
    v = judge("e4 e5 Nf3 d6 Bc4 h6 Nxe5")  # not one of the known traps, so the engine tells it
    assert v["trap"] is None and v["punishment"]["cost"]
    assert judge("e4 e5 Nf3")["punishment"] is None


def test_a_known_bait_is_never_called_fine(web, monkeypatch):
    """A quick search can score a mild bait just under the limit. It is still the trap."""
    from coach import judge

    monkeypatch.setattr(judge, "INACCURACY", 101)
    moves = ["e2e4", "e7e5", "b1c3", "g8f6", "f2f4", "e5f4"]
    v = web.post("/api/play/judge", json={"moves": moves}).json()
    assert v["trap"]["id"] == "vienna" and v["punishment"]["steps"][0]["san"] == "e5" and v["label"] not in ("best", "excellent", "good")
    assert v["better"]


def test_every_trap_says_what_it_costs(web):
    for t in web.get("/api/traps").json()["traps"]:
        moves = [m["uci"] for m in t["lead"] + t["fall"][:1]]
        v = web.post("/api/play/judge", json={"moves": moves}).json()
        assert v["trap"]["id"] == t["id"], t["id"]
        assert v["punishment"]["mate"] == (t["prize"] == "mate") and bool(v["punishment"]["cost"] or v["punishment"]["mate"]) == (t["prize"] != "position"), t["id"]


def test_winter_look_can_be_turned_off(web):
    assert web.get("/api/settings").json()["festive"] == "auto"
    assert web.post("/api/settings", json={"festive": "off"}).json()["festive"] == "off"
    assert web.post("/api/settings", json={"festive": "maybe"}).status_code == 422
    web.post("/api/settings", json={"festive": "auto"})


def test_opening_results_are_kept_apart(web):
    ref = "italian/quiet"
    web.post("/api/openings/result", json={"ref": ref, "ok": True, "skill": "punish"})
    line = next(l for c in web.get("/api/openings").json() for l in c["lines"] if l["ref"] == ref)
    assert line["step"] is None and line["punish"]["step"] == 1 and line["mistakes"]


def test_opening_lines_know_your_games(web):
    pgn = "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. O-O Nf6 1-0"
    gid = web.post("/api/games/paste", json={"pgn": pgn, "color": "white"}).json()["id"]
    line = next(l for c in web.get("/api/openings").json() for l in c["lines"] if l["ref"] == "italian/quiet")
    g = next(g for g in line["games"] if g["game"] == gid)
    assert (g["left"], g["played"], g["line"], g["ply"]) == ("you", "O-O", "c3", 6)


def test_finds_traps_in_your_games(web):
    pgn = "1. e4 e5 2. Nf3 Nc6 3. Bc4 Nd4 4. Nxe5 Qg5 5. O-O Qxe5 0-1"
    gid = web.post("/api/games/paste", json={"pgn": pgn, "color": "white"}).json()["id"]
    t = next(t for t in web.get("/api/traps").json()["traps"] if t["id"] == "shilling")
    met = next(m for m in t["met"] if m["game"] == gid)
    assert met["skill"] == "avoid" and met["fell"] and met["punished"] and met["played"] == "Nxe5" and met["ply"] == 6


def test_trap_results(web):
    def step(skill):
        return next(t for t in web.get("/api/traps").json()["traps"] if t["id"] == "legal")["skills"][skill]["step"]

    def answer(ref, ok, quiz=False):
        return web.post("/api/traps/result", json={"ref": ref, "ok": ok, "quiz": quiz})

    assert step("avoid") is None
    answer("legal/avoid", True)
    assert step("avoid") == 1 and step("set") is None
    assert answer("legal/avoid", True, quiz=True).json()["due"] is None and step("avoid") == 1  # not due, so no jump
    answer("legal/avoid", False, quiz=True)
    assert step("avoid") == 0
    assert answer("legal/nonsense", True).status_code == 404


def test_trap_quiz_mixes_and_is_playable(web):
    items = web.get("/api/traps/quiz").json()
    assert sorted(i["kind"] for i in items) == ["avoid"] * 4 + ["calm"] * 3 + ["set"] * 3
    for i in items:
        board = chess.Board()
        for uci in i["moves"]:
            board.push(board.parse_uci(uci))
        assert board.turn == (i["side"] == "white") and board.parse_uci(i["answer"]["uci"])
        assert i["bait"] is None or board.parse_uci(i["bait"])


def test_every_day_has_a_plan():
    from datetime import date
    from unittest.mock import patch

    leads = set()
    for day in (18, 19, 20):
        with patch("coach.plan.date") as fake:
            fake.today.return_value = date(2026, 12, day)
            short, long = plan.make_plan(30), plan.make_plan(60)
        leads |= {t["id"] for t in short["tasks"]} & {"opening", "endgame", "trap"}
        assert {"opening", "endgame", "trap"} <= {t["id"] for t in long["tasks"]}
    assert leads == {"opening", "endgame", "trap"}


@pytest.mark.parametrize("path, body", [
    ("/api/play/judge", {"moves": ["e2e5"]}), ("/api/analyse", {"start": "nonsense"}), ("/api/games/paste", {"pgn": "hello"}),
])
def test_bad_input_gets_a_clear_answer(web, path, body):
    r = web.post(path, json=body)
    assert r.status_code == 400 and r.json()["detail"]
