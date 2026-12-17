# Chess Coach

A personal chess trainer that runs on your own computer. Built for a player around 800–1000 on chess.com who wants to improve.

## Start

```
./run.sh
```

Then open http://localhost:8000. The first run on a new machine downloads about 400 MB (engine, puzzles, endgame tables); after that it works offline. Only importing games needs the internet.

To use it from your phone on the same network: `./run.sh --host 0.0.0.0`, then open `http://<your computer's IP>:8000`. There is no login, so only do this on a network you trust.

## What is in it

| Page | What it trains |
|---|---|
| **Today** | A daily plan that fits your time (15 to 60 minutes) and your weak spots |
| **Play** | Bots from about 400 to 2000. The coach can stop you before a blunder, give hints, and show the threat |
| **Puzzles** | 488,000 puzzles: rated, by theme, Rush, Survival, Streak, daily, review of missed ones, repetition sets |
| **Trainers** | Blunder preventer, finish the win, see ahead, defender, guess the move in famous games |
| **Board vision** | Loose pieces, all checks, coordinates, knight paths |
| **Lessons** | 14 short interactive lessons, in order |
| **Openings** | 7 courses, 34 lines, each move explained, repeated at growing intervals |
| **Endgames** | 21 drills against best defense. You are told the moment a win slips away |
| **My games** | Import from chess.com or Lichess, or paste a game. Reviews explain mistakes in words |
| **Analysis** | Free board with engine lines and a checks/captures/threats scan |
| **Progress** | Rating curve, themes, training days, recurring mistakes |

## Good to know

- Bot ratings are estimates. They were tuned by self-play against Stockfish's 1320 setting, not against people. If a bot feels too easy or too hard, move the slider.
- Puzzle ratings use the Lichess scale, which differs from chess.com's.
- Explanations come from rules plus engine lines, not from a language model.

## Your data

Everything personal is in `data/coach.db`. Copy that file to back it up, delete it to start over. The rest of `data/` can be downloaded again with `python -m coach.setup_data`.

## Code

`coach/` is the Python server (FastAPI), `web/` the interface (plain JavaScript, no build step). Teaching material is in `coach/content/` and easy to extend. After changing it, run the tests: they check every taught move with the engine and the endgame tables.

```
.venv/bin/python -m pytest
.venv/bin/python tools/calibrate_bots.py    # re-check bot strength, takes minutes
```

## Credits

Stockfish (GPL-3), Chessground (GPL-3), chess.js (BSD-2), python-chess (GPL-3), Figtree (OFL), and the Lichess puzzle database, opening names and tablebase files (CC0 data).
