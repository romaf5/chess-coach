# Chess Coach

A chess trainer that runs on your own computer, made for a player rated 800 to 1000 on chess.com.

It has puzzles, bots with a coach that warns you before a blunder, opening lines, opening traps, endgame drills, short lessons, and reviews of your own games imported from chess.com or Lichess.

![The Today page: a short plan for the day, the puzzle of the day and your progress](docs/today.webp)

## What it looks like

| A wrong opening move gets punished | A trap, and why you should not take |
| --- | --- |
| ![Opening trainer](docs/opening.webp) | ![Trap trainer](docs/trap.webp) |

| The coach stops you before a blunder | Your own games, reviewed |
| --- | --- |
| ![Game against a bot](docs/coach.webp) | ![Game review](docs/review.webp) |

The pictures show a made-up profile.

## Run it

You need Python 3.12. Tested on Linux (WSL).

```
git clone https://github.com/romaf5/chess-coach.git
cd chess-coach
./run.sh
```

Open http://localhost:8000. The first run downloads Stockfish, the Lichess puzzles and the endgame tables, about 400 MB in all. That can take 20 minutes, because the Lichess server is slow. After that only game import needs the internet.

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

## Openings and traps

Play a wrong move in an opening line and the board shows how it gets punished, then you try again. You also practise punishing the usual mistakes of the other side. Each of the 21 traps has three steps: see it, avoid it, set it. Both sections point to your own games where the line or trap came up.

## Winter look

From 1 December to 14 January the app dresses up: snow, lights, and a tree that lights a bauble for every finished task. Settings can turn it off or keep it all year.

<img src="docs/winter.webp" width="68%" alt="The Today page in winter"> <img src="docs/phone.webp" width="21%" alt="The same page on a phone">

## Data

Your progress is in `data/coach.db`. Back up that file, or delete it to start over. Everything else in `data/` can be downloaded again.

## Code

- `coach/`: Python server (FastAPI)
- `coach/content/`: openings, traps, endgames and lessons, as plain Python data
- `tools/opening_mistakes.py`: finds the mistakes to punish after you change an opening line, takes about five minutes
- `web/`: the interface, plain JavaScript without a build step

`.venv/bin/python -m pytest` runs the tests. They check every opening move, trap and endgame with Stockfish, so run them after editing the content. They expect Stockfish 19, the version the first run downloads.

## Credits

Stockfish, Chessground, chess.js, python-chess, the chess pieces by Colin M.L. Burnett, the Figtree font, and the Lichess puzzle database, opening names and endgame tables.

## License

GPL-3.0 or later, the same as Chessground and python-chess. The text is in [LICENSE](LICENSE).
