# Chess Coach

A chess trainer that runs on your own computer, made for a player rated 800 to 1000 on chess.com.

It has puzzles, bots with a coach that warns you before a blunder, opening lines, endgame drills, short lessons, and reviews of your own games imported from chess.com or Lichess.

## Run it

You need Python 3.12. Tested on Linux (WSL).

```
./run.sh
```

Open http://localhost:8000. The first run downloads Stockfish, the Lichess puzzles and the endgame tables, about 400 MB in all. After that only game import needs the internet.

`./run.sh --port 9000` changes the port.

## On your phone

The phone must be on the same Wi-Fi and the computer has to be on. There is no login, so only do this at home.

- Windows with WSL: start the app, then run `tools/phone.sh` once. It prints the address to open. Add `--port 9000` if you changed the app's port. `tools/phone.sh --off` undoes it.
- Linux: start with `./run.sh --host 0.0.0.0` and open `http://<computer's IP>:8000`. On other networks, such as a hotel's, start it without `--host`.

To keep it like an app, use "Add to Home Screen" in the phone's browser.

## Limits

- Bot ratings are guesses. They were tuned against Stockfish, not against people.
- Puzzle ratings are on the Lichess scale, not chess.com's.
- The coach's explanations come from fixed rules and engine lines. They are good at lost pieces and tactics, and vague about quiet moves.
- Lichess import has not been tested yet.

## Data

Your progress is in `data/coach.db`. Back up that file, or delete it to start over. Everything else in `data/` can be downloaded again.

## Code

- `coach/`: Python server (FastAPI)
- `coach/content/`: openings, endgames and lessons, as plain Python data
- `web/`: the interface, plain JavaScript without a build step

`.venv/bin/python -m pytest` runs the tests. They check every opening move and endgame with Stockfish, so run them after editing the content.

## Credits

Stockfish, Chessground, chess.js, python-chess, the Figtree font, and the Lichess puzzle database, opening names and endgame tables.
