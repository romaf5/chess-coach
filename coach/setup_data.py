"""One-time download of everything the app needs to run offline.

    python -m coach.setup_data

Safe to re-run: each step is skipped when its output already exists.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import platform
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Callable

import httpx
import zstandard

from . import config

SF = "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/"
MAC = (  # one file for both Apple and Intel chips
    "stockfish-macos-universal.tar.gz",
    "a1f0e3bcc5a6927a11fe6fc8e54a779754645f3c2bae2cf13420fd1957adaa77",
)
ENGINES = {
    ("linux", "x86_64"): (
        "stockfish-linux-x86-64-universal.tar.gz",
        "9defc0d4e55d49c65a6d042f3e571a39fcea499ade6dbe741b53b8c65e03611f",
    ),
    ("linux", "aarch64"): (
        "stockfish-linux-arm64-universal.tar.gz",
        "fe26cfd1d9db4c8af3d21e24d9ff34cacb31c1f940085a7583da11796f2bac01",
    ),
    ("darwin", "arm64"): MAC,
    ("darwin", "x86_64"): MAC,
}

NPM = "https://registry.npmjs.org/"
# (tarball, sha512 integrity, {path in package: path in web/vendor})
PACKAGES = [
    (
        "chessground/-/chessground-9.2.1.tgz",
        "KIdxm0zD69e62XRwdnFB0XUNYSzn5HM3pMazRCwpfruRUowFI8y+1OAK5YSyBff29myeV1/4o5Q8T191+Irbog==",
        {
            "dist/chessground.min.js": "chessground.js",
            "assets/chessground.base.css": "chessground.base.css",
            "assets/chessground.cburnett.css": "chessground.cburnett.css",
            "LICENSE": "chessground.LICENSE",
        },
    ),
    (
        "chess.js/-/chess.js-1.4.0.tgz",
        "BBJgrrtKQOzFLonR0l+k64A98NLemPwNsCskwb+29bRwobUa4iTm51E1kwGPbWXAcfdDa18nad6vpPPKPWarqw==",
        {"dist/esm/chess.js": "chess.js", "LICENSE": "chess.js.LICENSE"},
    ),
    (
        "@fontsource-variable/figtree/-/figtree-5.3.1.tgz",
        "TIXA8zIYPrUg5Vk3dNvKxRcQdUxx8rXs4UWPg6/YCb1C5WhxQjsVc9KUMRAtyjiD1+Q7MZi13/34AbGTJWkiLw==",
        {
            "files/figtree-latin-wght-normal.woff2": "figtree.woff2",
            "LICENSE": "figtree.LICENSE",
        },
    ),
]

PUZZLES_URL = "https://database.lichess.org/lichess_db_puzzle.csv.zst"
OPENINGS_URL = "https://raw.githubusercontent.com/lichess-org/chess-openings/master/{}.tsv"
TABLEBASE_URL = "https://tablebase.lichess.ovh/tables/standard/3-4-5-{kind}/{name}.{ext}"

# Keep the puzzle set focused on where a 800-1000 player is and is heading.
BUCKET = 100
MIN_RATING, MAX_RATING = 400, 2200
PER_BUCKET = 30_000


def patiently(action: Callable[[], None], label: str, tries: int = 8) -> None:
    """Retry on network trouble, waiting a little longer each time."""
    for attempt in range(1, tries + 1):
        try:
            return action()
        except httpx.TransportError as e:
            if attempt == tries:
                sys.exit(f"{label}: network problem ({e!r}). Re-run setup to continue where it stopped.")
            time.sleep(min(2 * attempt, 10))


def fetch(url: str, dest: Path, label: str) -> None:
    patiently(lambda: _fetch(url, dest, label), label)


def _fetch(url: str, dest: Path, label: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    with httpx.stream(
        "GET", url, follow_redirects=True, timeout=60, headers={"User-Agent": config.USER_AGENT}
    ) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        done, shown = 0, -1
        with part.open("wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
                done += len(chunk)
                pct = r.num_bytes_downloaded * 100 // total if total else 0  # the file may arrive compressed
                if pct // 10 != shown // 10:
                    shown = pct
                    print(f"  {label}: {done >> 20} MB {f'({pct}%)' if total else ''}", flush=True)
    part.rename(dest)


def digest(path: Path, algo: str) -> "hashlib._Hash":
    h = hashlib.new(algo)
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h


def own_engine() -> str | None:
    for p in sorted(config.ENGINE_DIR.glob("stockfish*")):
        if p.is_file() and p.stat().st_mode & 0o111:
            return str(p)
    return None


def find_engine() -> str | None:
    """Our own copy first, then whatever is on PATH."""
    return own_engine() or shutil.which("stockfish")


def setup_engine() -> None:
    if own_engine():
        return print("engine: already installed")
    build = ENGINES.get((sys.platform, platform.machine().lower()))
    if not build:
        if shutil.which("stockfish"):
            return print("engine: using the Stockfish that is already on this computer")
        sys.exit("There is no ready-made Stockfish for this computer. Install the stockfish package and re-run.")
    name, sha = build
    config.ENGINE_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=config.SHARED) as tmp:
        archive = Path(tmp) / name
        fetch(SF + name, archive, "Stockfish 19")
        if digest(archive, "sha256").hexdigest() != sha:
            sys.exit("Stockfish download failed its checksum; nothing was installed.")
        binary = Path(tmp) / "stockfish"
        with tarfile.open(archive) as tar:
            member = max(
                (m for m in tar if m.isfile() and Path(m.name).name.startswith("stockfish-")),
                key=lambda m: m.size,
            )
            source = tar.extractfile(member)
            assert source is not None
            with source, binary.open("wb") as out:
                shutil.copyfileobj(source, out)
        binary.chmod(0o755)
        try:
            reply = subprocess.run([binary], input="uci\nquit\n", capture_output=True, text=True, timeout=60).stdout
        except (OSError, subprocess.TimeoutExpired) as e:
            reply = repr(e)
        if "uciok" not in reply:
            sys.exit("Stockfish was downloaded but does not run on this computer; nothing was installed.")
        binary.rename(config.ENGINE_DIR / "stockfish")
    print("engine: installed")


def setup_vendor() -> None:
    config.VENDOR.mkdir(parents=True, exist_ok=True)
    for tarball, integrity, files in PACKAGES:
        if all((config.VENDOR / out).exists() for out in files.values()):
            continue
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "pkg.tgz"
            fetch(NPM + tarball, archive, tarball.split("/")[-1])
            if base64.b64encode(digest(archive, "sha512").digest()).decode() != integrity:
                sys.exit(f"{tarball} failed its checksum; nothing was installed.")
            with tarfile.open(archive) as tar:
                for src, out in files.items():
                    member = tar.extractfile("package/" + src)
                    assert member is not None
                    (config.VENDOR / out).write_bytes(member.read())
    print("web libraries: ready")


def setup_openings() -> None:
    if config.OPENINGS_TSV.exists():
        return print("opening names: already there")
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for letter in "abcde":
            part = Path(tmp) / letter
            fetch(OPENINGS_URL.format(letter), part, f"openings {letter.upper()}")
            rows += part.read_text().strip().splitlines()[1:]
    config.OPENINGS_TSV.write_text("\n".join(rows) + "\n")
    print(f"opening names: {len(rows)}")


def tablebase_names() -> list[str]:
    """All endings with up to 4 pieces, plus rook+pawn vs rook."""
    names, order = [], "QRBNP"
    for i, a in enumerate(order):
        names.append(f"K{a}vK")
        for b in order[i:]:
            names += [f"K{a}{b}vK", f"K{a}vK{b}"]
    return names + ["KRPvKR"]


def setup_tablebases() -> None:
    config.SYZYGY.mkdir(parents=True, exist_ok=True)
    wanted = [
        (config.SYZYGY / f"{n}.{ext}", TABLEBASE_URL.format(kind=kind, name=n, ext=ext))
        for n in tablebase_names()
        for kind, ext in (("wdl", "rtbw"), ("dtz", "rtbz"))
    ]
    missing = [(dest, url) for dest, url in wanted if not dest.exists()]
    with httpx.Client(timeout=120, follow_redirects=True) as client:

        def one(dest: Path, url: str) -> None:
            r = client.get(url)
            r.raise_for_status()
            dest.write_bytes(r.content)

        for dest, url in missing:
            patiently(lambda: one(dest, url), dest.name)
    print(f"endgame tablebases: ready ({len(missing)} files downloaded)", flush=True)


def keep(rating: int, deviation: int, popularity: int, plays: int) -> bool:
    return (
        MIN_RATING <= rating < MAX_RATING and deviation <= 90 and popularity >= 85 and plays >= 300
    )


def setup_puzzles() -> None:
    if config.PUZZLE_DB.exists():
        return print("puzzles: already imported")
    archive = config.SHARED / "lichess_db_puzzle.csv.zst"
    if not archive.exists():
        fetch(PUZZLES_URL, archive, "Lichess puzzles")
    tmp = config.PUZZLE_DB.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.executescript(
        """
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE puzzles(
            id INTEGER PRIMARY KEY, lid TEXT NOT NULL, fen TEXT NOT NULL, moves TEXT NOT NULL,
            rating INTEGER NOT NULL, themes TEXT NOT NULL, url TEXT NOT NULL, opening TEXT NOT NULL);
        CREATE TABLE puzzle_themes(
            theme TEXT NOT NULL, rating INTEGER NOT NULL, pid INTEGER NOT NULL,
            PRIMARY KEY(theme, rating, pid)) WITHOUT ROWID;
        """
    )
    counts: dict[int, int] = {}
    n = 0
    with archive.open("rb") as raw:
        stream = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(raw), "utf-8")
        for row in csv.DictReader(stream):
            rating = int(row["Rating"])
            if not keep(
                rating, int(row["RatingDeviation"]), int(row["Popularity"]), int(row["NbPlays"])
            ):
                continue
            bucket = rating // BUCKET
            if counts.get(bucket, 0) >= PER_BUCKET:
                continue
            counts[bucket] = counts.get(bucket, 0) + 1
            n += 1
            db.execute(
                "INSERT INTO puzzles VALUES(?,?,?,?,?,?,?,?)",
                (n, row["PuzzleId"], row["FEN"], row["Moves"], rating, row["Themes"],
                 row["GameUrl"], row["OpeningTags"] or ""),
            )
            db.executemany(
                "INSERT OR IGNORE INTO puzzle_themes VALUES(?,?,?)",
                [(t, rating, n) for t in row["Themes"].split()],
            )
            if n % 100_000 == 0:
                print(f"  puzzles imported: {n:,}", flush=True)
    db.execute("CREATE INDEX puzzles_rating ON puzzles(rating)")
    db.commit()
    db.close()
    tmp.rename(config.PUZZLE_DB)
    archive.unlink()
    print(f"puzzles: {n:,} imported")


def main() -> None:
    config.SHARED.mkdir(parents=True, exist_ok=True)
    setup_vendor()
    setup_engine()
    setup_openings()
    setup_tablebases()
    setup_puzzles()
    print("All set.")


if __name__ == "__main__":
    main()
