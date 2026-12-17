"""Turns positions and engine lines into plain-English coaching.

Everything here is rule-based: a claim such as "this forks the king and rook" is
made only when the geometry is on the board and the engine line backs it up.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import chess

VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
RANK = {**VALUE, chess.KING: 100}  # for "worth more than": the king outranks everything


@dataclass
class Idea:
    kind: str
    text: str  # verb phrase: "forks the king on e8 and the rook on a8"


def name(piece_type: int) -> str:
    return chess.piece_name(piece_type)


def at(board: chess.Board, sq: int) -> str:
    """'knight on f5'"""
    piece = board.piece_type_at(sq)
    return f"{name(piece)} on {chess.square_name(sq)}" if piece else chess.square_name(sq)


def join(parts: Iterable[str]) -> str:
    parts = list(parts)
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def material(board: chess.Board, color: chess.Color) -> int:
    return sum(
        VALUE[t] * (len(board.pieces(t, color)) - len(board.pieces(t, not color))) for t in VALUE
    )


def exchange(board: chess.Board, sq: int) -> int:
    """Most the side to move can win by starting captures on `sq` (0 = leave it alone)."""
    captures = list(board.generate_legal_captures(to_mask=chess.BB_SQUARES[sq]))
    if not captures:
        return 0
    move = min(captures, key=lambda m: RANK[board.piece_type_at(m.from_square)])
    return max(0, capture_gain(board, move))


def capture_gain(board: chess.Board, move: chess.Move) -> int:
    """Net pawns won by this capture once the recaptures on that square are done."""
    taken = board.piece_type_at(move.to_square)
    gain = VALUE[taken] if taken else (1 if board.is_en_passant(move) else 0)
    if move.promotion:
        gain += VALUE[move.promotion] - 1
    board.push(move)
    gain -= exchange(board, move.to_square)
    board.pop()
    return gain


def as_if_to_move(board: chess.Board, color: chess.Color) -> chess.Board | None:
    """The same position with `color` to move, or None when that would be illegal."""
    b = board.copy(stack=False)
    if b.turn != color:
        if b.is_check():
            return None
        b.turn = color
        b.ep_square = None
    return b


def loose(board: chess.Board, color: chess.Color) -> list[tuple[int, int]]:
    """Pieces of `color` the opponent could win right now: [(square, pawns lost)], worst first."""
    b = as_if_to_move(board, not color)
    if b is None:
        return []
    found = []
    for sq, piece in b.piece_map().items():
        if piece.color == color and piece.piece_type != chess.KING:
            gain = exchange(b, sq)
            if gain > 0:
                found.append((sq, gain))
    return sorted(found, key=lambda x: -x[1])


def line_san(board: chess.Board, pv: list[chess.Move], n: int = 6) -> str:
    return board.variation_san(pv[:n]) if pv else ""


def line_gain(board: chess.Board, pv: list[chess.Move], n: int = 8) -> int:
    """Pawns gained by the side to move over the engine line, measured at a quiet moment."""
    me, start = board.turn, material(board, board.turn)
    b = board.copy(stack=False)
    for move in pv[:n]:
        b.push(move)
    # If it stops mid-exchange, let the side to move finish the recapture.
    pending = max((exchange(b, m.to_square) for m in pv[min(n, len(pv)) - 1 : n]), default=0)
    return material(b, me) - start + (pending if b.turn == me else -pending)


def rays(board: chess.Board, sq: int) -> list[tuple[int, int]]:
    """(front, behind) enemy pairs lined up from the slider on `sq`."""
    piece = board.piece_at(sq)
    assert piece is not None
    steps = []
    if piece.piece_type in (chess.BISHOP, chess.QUEEN):
        steps += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    if piece.piece_type in (chess.ROOK, chess.QUEEN):
        steps += [(1, 0), (-1, 0), (0, 1), (0, -1)]
    out = []
    for df, dr in steps:
        f, r, hit = chess.square_file(sq) + df, chess.square_rank(sq) + dr, []
        while 0 <= f < 8 and 0 <= r < 8 and len(hit) < 2:
            target = board.piece_at(chess.square(f, r))
            if target:
                if target.color == piece.color:
                    break
                hit.append(chess.square(f, r))
            f, r = f + df, r + dr
        if len(hit) == 2:
            out.append((hit[0], hit[1]))
    return out


def is_target(board: chess.Board, attacker: int, sq: int) -> bool:
    """An enemy piece on `sq` that the attacker would be happy to take."""
    victim, hunter = board.piece_at(sq), board.piece_at(attacker)
    if not victim or not hunter or victim.color == hunter.color:
        return False
    if victim.piece_type == chess.KING:
        return True
    if victim.piece_type == chess.PAWN:
        return False
    defended = bool(board.attackers(victim.color, sq))
    return RANK[victim.piece_type] > RANK[hunter.piece_type] or not defended


def tactics(board: chess.Board, move: chess.Move) -> list[Idea]:
    """Tactical points of `move`, strongest first."""
    me, ideas = board.turn, []
    to = move.to_square
    was = board.copy(stack=False)
    now = board.copy(stack=False)
    now.push(move)
    mover = now.piece_type_at(to)
    assert mover is not None

    if now.is_checkmate():
        king = now.king(not me)
        assert king is not None
        back = chess.square_rank(king) == (7 if me == chess.WHITE else 0)
        if back and mover in (chess.ROOK, chess.QUEEN) and chess.square_rank(to) == chess.square_rank(king):
            return [Idea("backRankMate", "is checkmate on the back rank: the king has no escape square")]
        if mover == chess.KNIGHT and all(
            (p := now.piece_at(s)) and p.color != me for s in chess.SquareSet(chess.BB_KING_ATTACKS[king])
        ):
            return [Idea("smotheredMate", "is a smothered mate: the king is boxed in by its own pieces")]
        return [Idea("mate", "is checkmate")]

    if move.promotion:
        ideas.append(Idea("promotion", f"promotes to a {name(move.promotion)}"))

    if board.is_capture(move):
        gain = capture_gain(board.copy(stack=False), move)
        if gain >= 1:
            victim = was.piece_type_at(to) or chess.PAWN
            free = not was.attackers(not me, to)
            label = f"{name(victim)} on {chess.square_name(to)}"
            if gain >= VALUE[victim] and free:
                ideas.append(Idea("hangingPiece", f"takes the undefended {label} for free"))
            elif gain >= VALUE[victim]:
                ideas.append(Idea("hangingPiece", f"wins the {label}"))
            else:
                ideas.append(Idea("goodTrade", f"captures the {label} with something worth less"))

    safe = exchange(now, to) == 0
    hit = [s for s in now.attacks(to) if is_target(now, to, s)]
    if safe and len(hit) >= 2:
        hit.sort(key=lambda s: -RANK[now.piece_type_at(s) or 1])
        ideas.append(Idea("fork", "forks " + join("the " + at(now, s) for s in hit[:3])))

    for sq in chess.SquareSet(now.occupied_co[me]):
        kind = now.piece_type_at(sq)
        if sq == to or kind not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
            continue
        opened = set(now.attacks(sq)) - set(was.attacks(sq))
        for target in opened:
            if is_target(now, sq, target) and move.from_square in chess.SquareSet(chess.between(sq, target)):
                check = now.piece_type_at(target) == chess.KING
                ideas.append(
                    Idea(
                        "discoveredAttack",
                        f"uncovers {'a check' if check else 'an attack'} from the {at(now, sq)}"
                        + ("" if check else f" on the {at(now, target)}"),
                    )
                )
                break

    if safe and mover in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        for front, behind in rays(now, to):
            a, b = now.piece_type_at(front), now.piece_type_at(behind)
            assert a and b
            if RANK[b] > RANK[a] and a != chess.PAWN and (b == chess.KING or RANK[b] > RANK[mover]):
                ideas.append(Idea("pin", f"pins the {at(now, front)} to the {name(b)} behind it"))
            elif RANK[a] > RANK[b] and b != chess.PAWN and is_target(now, to, front) and (
                RANK[b] > RANK[mover] or not now.attackers(not me, behind)
            ):
                ideas.append(
                    Idea("skewer", f"skewers the {at(now, front)}, with the {at(now, behind)} behind it")
                )

    if board.is_capture(move):
        guarded = set(was.attacks(to))
        before = {s for s, _ in loose(was, not me)}
        for sq, gain in loose(now, not me):
            if gain >= 2 and sq in guarded and sq not in before:
                ideas.append(Idea("capturingDefender", f"removes the piece protecting the {at(now, sq)}"))
                break

    if not board.is_capture(move):
        for sq in now.attacks(to):
            victim = now.piece_at(sq)
            if victim and victim.color != me and VALUE[victim.piece_type] >= 3 and trapped(now, sq):
                ideas.append(Idea("trappedPiece", f"traps the {at(now, sq)}: it has no safe square"))
                break
    return ideas


def trapped(board: chess.Board, sq: int) -> bool:
    """The piece on `sq` (side to move) is under attack and every move with it still loses it."""
    color = board.color_at(sq)
    if board.turn != color or board.is_check():
        return False
    if sq not in {s for s, gain in loose(board, color) if gain >= 2}:
        return False
    for move in board.generate_legal_moves(from_mask=chess.BB_SQUARES[sq]):
        gained = VALUE[board.piece_type_at(move.to_square) or chess.KING]
        board.push(move)
        lost = exchange(board, move.to_square)
        board.pop()
        if lost - gained < 2:
            return False
    return True


def phase(board: chess.Board, ply: int = 99) -> str:
    pieces = sum(len(board.pieces(t, c)) for t in (2, 3, 4, 5) for c in chess.COLORS)
    if pieces <= 6:
        return "endgame"
    return "opening" if ply < 20 else "middlegame"


def is_passed(board: chess.Board, sq: int, color: chess.Color) -> bool:
    f, r = chess.square_file(sq), chess.square_rank(sq)
    for enemy in board.pieces(chess.PAWN, not color):
        ef, er = chess.square_file(enemy), chess.square_rank(enemy)
        if abs(ef - f) <= 1 and (er > r if color == chess.WHITE else er < r):
            return False
    return True


def purpose(board: chess.Board, move: chess.Move) -> str:
    """Why a quiet move makes sense, as a verb phrase."""
    me, piece = board.turn, board.piece_type_at(move.from_square)
    now = board.copy(stack=False)
    now.push(move)
    if board.is_castling(move):
        return "gets your king to safety and brings the rook into play"
    if board.is_check():
        if piece == chess.KING:
            return "steps out of check"
        return "captures the checking piece" if board.is_capture(move) else "blocks the check"
    last = board.peek() if board.move_stack else None
    if board.is_capture(move):
        if last and last.to_square == move.to_square:
            return "takes back"
        if material(board, me) >= 3:
            return "trades pieces while you are ahead, which makes the win simpler"
        return f"trades off the {at(board, move.to_square)}" if board.piece_at(move.to_square) else "captures en passant"
    mine = loose(board, me)
    still = {s for s, _ in loose(now, me)}
    if mine and mine[0][1] >= 2:
        sq = mine[0][0]
        if sq == move.from_square and move.to_square not in still:
            return f"moves the attacked {name(piece or 1)} to safety"
        if sq not in still and sq != move.from_square:
            return f"protects the {at(board, sq)}"
    if not now.is_check():
        before = {s for s, _ in loose(board, not me)}
        new = [s for s, gain in loose(now, not me) if gain >= 2 and s not in before]
        if new:
            return f"threatens the {at(now, new[0])}"
    stage = phase(board, board.ply())
    home = 0 if me == chess.WHITE else 7
    if piece in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(move.from_square) == home:
        return f"develops the {name(piece)}"
    if piece == chess.PAWN:
        if is_passed(now, move.to_square, me) and stage == "endgame":
            return "pushes the passed pawn closer to promotion"
        if chess.square_file(move.to_square) in (3, 4) and stage != "endgame":
            return "takes space in the center"
    if piece == chess.ROOK:
        file = chess.BB_FILES[chess.square_file(move.to_square)]
        if not now.pieces(chess.PAWN, me) & file:
            return "puts the rook on an open file"
    if piece == chess.KING and stage == "endgame":
        return "brings the king into the game, where it belongs in an endgame"
    if now.is_check():
        return "gives check and keeps the initiative"
    if piece not in (chess.PAWN, chess.KING) and len(now.attacks(move.to_square)) > len(
        board.attacks(move.from_square)
    ) + 1:
        return f"puts the {name(piece or 1)} on a more active square"
    return "is the most useful quiet move here"


def describe(board: chess.Board, move: chess.Move, pv: list[chess.Move] | None = None) -> Idea:
    """The main point of a move. With an engine line, tactics must actually pay off to be named."""
    ideas = tactics(board, move)
    if ideas:
        sure = {"mate", "backRankMate", "smotheredMate", "promotion", "hangingPiece"}
        if pv is None or ideas[0].kind in sure or line_gain(board, pv) >= 2:
            top = ideas[0]
            if len(ideas) > 1 and top.kind in ("hangingPiece", "goodTrade") and ideas[1].kind == "fork":
                return Idea("fork", f"{top.text} and {ideas[1].text}")
            return top
    if pv and (forced := forcing(board, pv)):
        return forced
    return Idea("quiet", purpose(board, move))


def forcing(board: chess.Board, pv: list[chess.Move]) -> Idea | None:
    """The point of a move that only shows a few moves later, read off the line itself."""
    me, b = board.turn, board.copy(stack=False)
    captures: list[tuple[int, str, int]] = []
    for i, move in enumerate(pv[:9]):
        if b.turn == me and i > 0 and b.is_capture(move):
            victim = b.piece_type_at(move.to_square) or chess.PAWN
            captures.append((VALUE[victim], b.san(move), victim))
        b.push(move)
    taken = len(pv) > 1 and pv[1].to_square == pv[0].to_square
    piece = name(board.piece_type_at(pv[0].from_square) or 1)
    if b.is_checkmate() and b.turn != me:
        return Idea("mateThreat", f"gives up the {piece} to force checkmate" if taken else "forces checkmate")
    if line_gain(board, pv) < 2 or not captures:
        return None
    _, san, victim = max(captures, key=lambda c: c[0])
    if taken:
        after = board.copy(stack=False)
        after.push(pv[0])
        lured = name(after.piece_type_at(pv[1].from_square) or 1)
        return Idea("deflection", f"lures the {lured} away, and then {san} wins the {name(victim)}")
    return Idea("combination", f"sets up {san}, winning the {name(victim)}")


CATEGORIES = {
    "hung_piece": "Left a piece hanging",
    "ignored_threat": "Missed an opponent's threat",
    "allowed_tactic": "Walked into a tactic",
    "allowed_mate": "Allowed checkmate",
    "missed_mate": "Missed checkmate",
    "missed_free_piece": "Missed a free piece",
    "missed_tactic": "Missed a tactic",
    "opening": "Opening principles",
    "endgame": "Endgame technique",
    "positional": "Plans and piece activity",
}


def opening_lapse(board: chess.Board, move: chess.Move) -> str | None:
    """Which opening principle a move breaks, if any."""
    piece = board.piece_type_at(move.from_square)
    home = 0 if board.turn == chess.WHITE else 7
    undeveloped = [
        s
        for t in (chess.KNIGHT, chess.BISHOP)
        for s in board.pieces(t, board.turn)
        if chess.square_rank(s) == home
    ]
    if piece == chess.QUEEN and len(undeveloped) >= 3:
        return "The queen came out early. It gets chased around while your opponent develops."
    if piece == chess.KING and not board.is_castling(move) and board.has_castling_rights(board.turn):
        return "Moving the king gives up castling, so it stays stuck in the center."
    if piece in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(move.from_square) != home and len(undeveloped) >= 2:
        return "This moves the same piece again while others are still at home. Develop a new piece instead."
    if piece == chess.PAWN and chess.square_file(move.from_square) in (0, 7) and len(undeveloped) >= 2:
        return "An edge pawn move does little here. Develop a piece or fight for the center."
    if piece == chess.PAWN and chess.square_file(move.from_square) == 5 and board.has_castling_rights(board.turn):
        return "Moving the f-pawn opens lines toward your own king."
    return None


def explain_mistake(
    board: chess.Board, played: chess.Move, best: "Line", reply: "Line"  # noqa: F821
) -> dict[str, str]:
    """Why `played` was bad and what was better. `reply` is the engine's view after `played`."""
    me = board.turn
    after = board.copy(stack=False)
    after.push(played)
    best_move = best.pv[0]
    best_san = board.san(best_move)
    sign = 1 if me == chess.WHITE else -1
    my_mate = best.mate is not None and best.mate * sign > 0
    their_mate = reply.mate is not None and reply.mate * sign < 0

    category, why = "", ""
    better = f"{best_san}, which {describe(board, best_move, best.pv).text}."

    if their_mate and not (best.mate is not None and best.mate * sign < 0):
        n = abs(reply.mate or 1)
        category = "allowed_mate"
        why = f"This allows mate in {n}: {line_san(after, reply.pv, 2 * n - 1)}."
    elif my_mate:
        n = abs(best.mate or 1)
        category = "missed_mate"
        why = f"You had checkmate in {n}."
        better = f"{line_san(board, best.pv, 2 * n - 1)}."
    elif reply.pv:
        punish = reply.pv[0]
        punish_san = after.san(punish)
        gain = capture_gain(after.copy(stack=False), punish) if after.is_capture(punish) else 0
        victim = after.piece_at(punish.to_square)
        won = VALUE[board.piece_type_at(played.to_square) or chess.KING]  # what our own move just captured
        if gain - won >= 2 and victim:
            sq = punish.to_square
            what = at(after, sq)
            already = {s for s, g in loose(board, me) if g >= 2}
            if sq == played.to_square:
                category = "hung_piece"
                why = f"The {what} can be taken there: {punish_san} wins material."
            elif sq in already:
                category = "ignored_threat"
                why = f"Your {what} was already under attack, and this move does nothing about it. {punish_san} wins material."
            else:
                category = "hung_piece"
                why = f"This leaves your {what} without enough protection. {punish_san} wins material."
        elif line_gain(after, reply.pv) >= 2:
            ideas = tactics(after, punish)
            if ideas:
                category = "allowed_tactic"
                why = f"It allows {punish_san}, which {ideas[0].text}."
            else:
                category = "allowed_tactic"
                why = f"It loses material by force: {line_san(after, reply.pv, 5)}."
        elif won == 0 and line_gain(after, reply.pv) == 1 and best.win(me) - reply.win(me) >= 10:
            category = "allowed_tactic"
            why = f"It costs a pawn: {line_san(after, reply.pv, 5)}."

    if not category:
        ideas = tactics(board, best_move)
        gain = capture_gain(board.copy(stack=False), best_move) if board.is_capture(best_move) else 0
        if gain >= 2:
            category, why = "missed_free_piece", f"There was material to win: the {at(board, best_move.to_square)} could be taken."
        elif line_gain(board, best.pv) >= 2:
            category, why = "missed_tactic", "You had a tactic that wins material."
            if not ideas:
                better = f"{line_san(board, best.pv, 5)} wins material."
        else:
            stage = phase(board, board.ply())
            lapse = opening_lapse(board, played) if stage == "opening" else None
            drop = best.win(me) - reply.win(me)
            answer = f" The strongest reply is {line_san(after, reply.pv, 3)}." if reply.pv else ""
            if lapse:
                category, why = "opening", lapse
            elif stage == "endgame":
                category = "endgame"
                why = ("This changes the result of the endgame." if drop >= 15 else "This gives up ground in the endgame, where every move counts.") + answer
            elif drop >= 10:
                category, why = "positional", "No piece is lost at once, but your position gets much worse." + answer
            else:
                category, why = "positional", "Nothing is lost outright, but it makes your position harder to play."
    return {"category": category, "why": why, "better": better, "best": best_san}


def scan(board: chess.Board) -> dict[str, list[dict[str, str]]]:
    """The checks-captures-threats habit, filled in for the side to move."""
    me = board.turn
    checks = [m for m in board.legal_moves if board.gives_check(m)]
    captures = [(m, capture_gain(board, m)) for m in list(board.legal_moves) if board.is_capture(m)]
    captures.sort(key=lambda x: -x[1])
    return {
        "checks": [{"san": board.san(m), "uci": m.uci()} for m in checks],
        "captures": [
            {"san": board.san(m), "uci": m.uci(), "note": "wins material" if g > 0 else "even trade" if g == 0 else "loses material"}
            for m, g in captures
        ],
        "mine_loose": [{"square": chess.square_name(s), "text": at(board, s)} for s, _ in loose(board, me)],
        "theirs_loose": [{"square": chess.square_name(s), "text": at(board, s)} for s, _ in loose(board, not me)],
    }


def hint(board: chess.Board, best: "Line") -> list[str]:  # noqa: F821
    """Three hints, each giving away a little more."""
    move = best.pv[0]
    idea = describe(board, move, best.pv)
    nudges = {
        "hangingPiece": "Something of theirs is not properly protected. Count attackers and defenders.",
        "goodTrade": "Look at your captures. One of them wins more than it costs.",
        "fork": "One of your pieces can attack two things at once.",
        "pin": "Two of their pieces are lined up. Use a bishop, rook or queen.",
        "skewer": "Two of their pieces are lined up. Use a bishop, rook or queen.",
        "discoveredAttack": "Moving one piece can open a line for another.",
        "capturingDefender": "One of their pieces is doing an important guarding job. Can you remove it?",
        "trappedPiece": "One of their pieces is short of squares.",
        "promotion": "Look at your pawns.",
    }
    sign = 1 if board.turn == chess.WHITE else -1
    if best.mate is not None and best.mate * sign > 0:
        first = "There is a forced checkmate. Start with the checks."
    elif idea.kind in nudges:
        first = nudges[idea.kind]
    elif loose(board, board.turn):
        first = "Before anything else: is one of your own pieces in danger?"
    elif phase(board, board.ply()) == "opening":
        first = "No tactics here. Which piece is still at home, and where does it belong?"
    else:
        first = "No forced win here. Find your least active piece and improve it."
    piece = board.piece_type_at(move.from_square)
    return [
        first,
        f"Look at your {name(piece or 1)} on {chess.square_name(move.from_square)}.",
        f"{board.san(move)} {idea.text}.",
    ]


THEMES = {
    "mateIn1": ("Mate in 1", "Deliver checkmate in a single move. Look at every check."),
    "mateIn2": ("Mate in 2", "A forcing move first, then mate. Start with checks that leave few replies."),
    "mateIn3": ("Mate in 3", "Three forcing moves in a row."),
    "hangingPiece": ("Hanging piece", "A piece has too few defenders. Take it."),
    "fork": ("Fork", "One piece attacks two or more targets at once."),
    "pin": ("Pin", "A piece cannot move without exposing something more valuable behind it."),
    "skewer": ("Skewer", "The valuable piece is in front. When it moves, you take what is behind."),
    "discoveredAttack": ("Discovered attack", "Moving one piece opens the line of another."),
    "doubleCheck": ("Double check", "Two pieces give check at once, so the king must move."),
    "capturingDefender": ("Remove the defender", "Take the piece that was protecting the real target."),
    "deflection": ("Deflection", "Force a defender away from its job."),
    "attraction": ("Decoy", "Lure a piece onto a bad square."),
    "trappedPiece": ("Trapped piece", "Attack a piece that has nowhere to go."),
    "backRankMate": ("Back-rank mate", "The king is stuck behind its own pawns."),
    "smotheredMate": ("Smothered mate", "A knight mates a king boxed in by its own pieces."),
    "kingsideAttack": ("Kingside attack", "Break through against a castled king."),
    "exposedKing": ("Exposed king", "The king has lost its cover."),
    "sacrifice": ("Sacrifice", "Give material to get more back, or mate."),
    "defensiveMove": ("Defense", "Find the only move that holds."),
    "advancedPawn": ("Advanced pawn", "A far-advanced pawn decides the game."),
    "promotion": ("Promotion", "Get a pawn to the last rank."),
    "endgame": ("Endgame tactics", "Tactics with few pieces left."),
    "pawnEndgame": ("Pawn endgame", "Only kings and pawns."),
    "rookEndgame": ("Rook endgame", "Rooks and pawns."),
    "opening": ("Opening tactics", "Tactics in the first moves."),
    "zugzwang": ("Zugzwang", "Any move makes things worse, and it is their turn."),
    "quietMove": ("Quiet move", "No check, no capture, and still the strongest move."),
    "intermezzo": ("In-between move", "Insert a stronger threat before the expected recapture."),
}
