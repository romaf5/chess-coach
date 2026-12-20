"""The daily plan and the progress report.

Time split follows what coaches recommend below 1200: tactics first and most,
then playing with review, then small doses of endgames and openings.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from datetime import date, timedelta
from typing import Any

from . import db, endgame, openings, puzzles, traps
from .content.lessons import LESSONS
from .explain import CATEGORIES, THEMES


def next_lesson() -> dict[str, Any] | None:
    done = db.done("lesson")
    return next((l for l in LESSONS if l["id"] not in done), None)


def next_endgame() -> dict[str, Any]:
    items = endgame.catalogue()
    return min(items, key=lambda d: d["times"])


def next_opening() -> dict[str, Any]:
    """A due line first, then new lines from a course already started, then the first course."""
    all_courses = openings.with_progress()
    lines = [(c, l) for c in all_courses for l in c["lines"]]
    due = [x for x in lines if x[1]["due"] or x[1]["punish"]["due"]]
    if due:
        return due[0][1]
    started = {c["id"] for c, l in lines if l["step"] is not None}
    order = sorted(lines, key=lambda x: (x[1]["step"] is not None, x[0]["id"] not in started if started else False))
    return order[0][1]


def today_plan() -> dict[str, Any]:
    """Made once a day, so finishing a task ticks it off instead of swapping in the next one."""
    minutes = int(db.settings()["minutes"])
    key = f"{db.today()}/{minutes}"
    with db.connect() as con:
        row = con.execute("SELECT body FROM plans WHERE key=?", (key,)).fetchone()
        if row is None:
            body = json.dumps(make_plan(minutes))
            con.execute("INSERT INTO plans VALUES(?,?)", (key, body))
        else:
            body = row["body"]
        made = json.loads(body)
        counts = Counter(
            {r["kind"]: r["c"] for r in con.execute("SELECT kind, COUNT(*) c FROM activity WHERE day=? GROUP BY kind", (db.today(),))}
        )
        counts["theme"] = con.execute(
            "SELECT COUNT(*) c FROM attempts WHERE mode='theme' AND ts>=?",
            (time.mktime(date.today().timetuple()),),
        ).fetchone()["c"]
        counts["puzzle"] = con.execute(
            "SELECT COUNT(*) c FROM attempts WHERE mode IN ('rated','daily') AND ts>=?",
            (time.mktime(date.today().timetuple()),),
        ).fetchone()["c"]
    for t in made["tasks"]:
        t["done"] = min(counts[t["id"]], t["target"])
    return made


def make_plan(minutes: int) -> dict[str, Any]:
    focus = puzzles.focus_theme()
    due = len(db.due_cards("puzzle")) + len(db.due_cards("mistake"))
    lesson, drill, line, trap = next_lesson(), next_endgame(), next_opening(), traps.next_trap()

    rated = {"id": "puzzle", "title": "Rated puzzles", "why": "Tactics decide most games at your level.",
             "target": 8 if minutes <= 15 else 10 if minutes <= 30 else 15, "link": "#/puzzles/rated", "minutes": 8}
    weak = {"id": "theme", "title": f"Focus theme: {focus['name']}", "why": focus["why"],
            "target": 5, "link": f"#/puzzles/theme/{focus['id']}", "minutes": 5}
    review = {"id": "review", "title": "Repeat what you missed", "why": "Puzzles you failed come back until they stick.",
              "target": min(due, 10), "link": "#/puzzles/review", "minutes": 4}
    blunder = {"id": "blunder", "title": "Blunder preventer", "why": "Two moves, one is a blunder. Trains your safety check.",
               "target": 5, "link": "#/trainers/blunder", "minutes": 4}
    end = {"id": "endgame", "title": f"Endgame: {drill['name']}", "why": drill["idea"],
           "target": 1, "link": f"#/endgames/{drill['id']}", "minutes": 4}
    opening = {"id": "opening", "title": f"Opening: {line['name']}", "why": "A few solid moves you understand, not theory.",
               "target": 1, "link": f"#/openings/{line['ref']}", "minutes": 4}
    snare = {"id": "trap", "title": f"Opening trap: {trap['name']}", "why": "Learn not to fall for it, then how to set it.",
             "target": 2, "link": f"#/traps/{trap['id']}", "minutes": 4}
    vision = {"id": "vision", "title": "Board vision", "why": "See loose pieces and checks without searching.",
              "target": 1, "link": "#/vision", "minutes": 3}
    game = {"id": "game", "title": "One coached game", "why": "Use what you trained. The coach stops you before big mistakes.",
            "target": 1, "link": "#/play", "minutes": 15}
    learn = lesson and {"id": "lesson", "title": f"Lesson: {lesson['name']}", "why": lesson["why"],
                        "target": 1, "link": f"#/learn/{lesson['id']}", "minutes": 5}

    turn = date.today().toordinal() % 3  # a different one of these leads each day
    side = ([opening, end, snare] * 2)[turn : turn + 3]
    tasks: list[Any] = [learn, rated]
    if due:
        tasks.append(review)
    if minutes >= 30:
        tasks += [weak, blunder]
    tasks += side[:1]
    if minutes >= 45:
        tasks += [game]
    if minutes >= 60:
        tasks += side[1:] + [vision]
    tasks = [t for t in tasks if t]

    return {"tasks": tasks, "minutes": sum(t["minutes"] for t in tasks), "focus": focus}


def activity(weeks: int = 26) -> list[dict[str, Any]]:
    start = date.today() - timedelta(days=date.today().weekday() + 7 * (weeks - 1))
    with db.connect() as con:
        n = {r["day"]: r["c"] for r in con.execute("SELECT day, COUNT(*) c FROM activity GROUP BY day")}
    days = (date.today() - start).days + 1
    return [{"day": (d := (start + timedelta(days=i)).isoformat()), "n": n.get(d, 0)} for i in range(days)]


ADVICE = {
    "hung_piece": ("Do the safety check before every move.", "#/trainers/blunder", "Blunder preventer"),
    "ignored_threat": ("Ask what the last move threatens before you look for your own.", "#/vision/loose", "Spot loose pieces"),
    "allowed_tactic": ("Look at your opponent's checks and captures after your move.", "#/puzzles/theme/fork", "Practice forks"),
    "allowed_mate": ("King safety first. Learn the common patterns from the other side.", "#/puzzles/theme/backRankMate", "Back-rank mates"),
    "missed_mate": ("Look at every check, even the silly ones.", "#/puzzles/theme/mateIn2", "Mates in 2"),
    "missed_free_piece": ("Scan for undefended pieces each move.", "#/puzzles/theme/hangingPiece", "Hanging pieces"),
    "missed_tactic": ("Keep solving a little every day.", "#/puzzles/rated", "Rated puzzles"),
    "opening": ("Develop, fight for the center, castle.", "#/learn/opening-principles", "Opening principles"),
    "endgame": ("A few basic endings are worth many points.", "#/endgames", "Endgame drills"),
    "positional": ("Improve your worst-placed piece.", "#/learn/plans", "What to do without tactics"),
}


def progress() -> dict[str, Any]:
    with db.connect() as con:
        history = con.execute("SELECT ts, rating FROM ratings WHERE kind='puzzle' ORDER BY ts").fetchall()
        games = con.execute("SELECT * FROM games ORDER BY played").fetchall()
        mistakes = con.execute(
            "SELECT m.* FROM mistakes m JOIN games g ON g.id=m.game_id ORDER BY g.played DESC LIMIT 500"
        ).fetchall()
        solved = con.execute("SELECT COUNT(*) n, COALESCE(SUM(solved),0) ok FROM attempts").fetchone()
    by_day: dict[str, float] = {}
    for r in history:
        by_day[db.when(r["ts"])] = r["rating"]
    reviewed = [g for g in games if g["accuracy"] is not None]
    kinds = Counter(m["category"] for m in mistakes)
    phases = Counter(m["phase"] for m in mistakes)
    timed = [m for m in mistakes if m["seconds"] is not None]
    by_opening: dict[str, list[int]] = {}
    for g in games:
        if g["source"] != "coach" and g["outcome"] in ("win", "draw", "loss"):
            row = by_opening.setdefault(f"{g['color']}|{g['opening'].split(':')[0]}", [0, 0, 0])
            row[("win", "draw", "loss").index(g["outcome"])] += 1
    return {
        "rating": [{"day": d, "rating": round(r)} for d, r in by_day.items()],
        "themes": puzzles.theme_stats(),
        "activity": activity(),
        "bests": db.bests(),
        "streak": db.day_streak(),
        "puzzles": {"n": solved["n"], "solved": solved["ok"]},
        "games": {
            "total": len(games), "reviewed": len(reviewed),
            "accuracy": [{"id": g["id"], "day": db.when(g["played"]), "accuracy": g["accuracy"], "outcome": g["outcome"]} for g in reviewed[-40:]],
            "mistakes": [
                {"id": k, "name": CATEGORIES[k], "n": n, "advice": ADVICE[k][0], "link": ADVICE[k][1], "action": ADVICE[k][2]}
                for k, n in kinds.most_common()
            ],
            "phases": dict(phases),
            "quick": {"n": sum(m["seconds"] < 5 for m in timed), "of": len(timed)},
            "openings": sorted(
                ({"color": k.split("|")[0], "name": k.split("|")[1], "win": v[0], "draw": v[1], "loss": v[2]} for k, v in by_opening.items()),
                key=lambda o: -(o["win"] + o["draw"] + o["loss"]),
            )[:12],
        },
        "theme_names": {k: v[0] for k, v in THEMES.items()},
    }
