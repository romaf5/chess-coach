"""Lessons in learning order. Each page has text and may have a board, arrows and a task.

Tasks: {"find": [uci, ...]} = play one of these moves; {"ask", "options", "answer"} = a quick question.
`practice`: puzzle themes to train right after.
"""

LESSONS = [
    {"id": "safety-check", "name": "The ten-second safety check", "why": "Most games under 1200 are decided by one-move blunders. This habit fixes that.", "practice": ["mateIn1", "hangingPiece"], "pages": [
        {"text": "Before every move, look at three things in this order: **checks, captures, threats**. First what your opponent could do to you, then what you can do to them."},
        {"fen": "r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3", "arrows": [["h5", "f7"], ["c4", "f7"]], "text": "You are Black. What does White threaten? Two pieces aim at f7, and only your king protects it. **Stop the mate.**", "find": ["g7g6", "d8e7", "d8f6"], "good": "Right. You saw the threat first and then picked a move. ...g6 is best because it also attacks the queen.", "hint": "Guard f7, or block the queen's path to it."},
        {"fen": "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4", "text": "Now you are White, and Black attacked your queen with ...Nf6 without doing the check. **Look at your checks and captures.**", "find": ["h5f7"], "good": "Checkmate. Black played a natural move and forgot one question: what is my opponent threatening?", "hint": "Which capture is also a check?"},
        {"text": "One last look before you let go of the piece: **is the square I am moving to safe, and did I leave something behind?** Use the Blunder Preventer trainer to make this automatic."},
    ]},
    {"id": "counting", "name": "Attackers and defenders", "why": "Know whether a capture wins material before you make it.", "practice": ["hangingPiece", "capturingDefender"], "pages": [
        {"text": "Pawn 1, knight 3, bishop 3, rook 5, queen 9. To see if a capture works, **count attackers against defenders**. More attackers than defenders usually means you win something."},
        {"fen": "4k2r/ppp2ppp/2n5/4p3/8/5N2/PPP2PPP/4R1K1 w k - 0 1", "arrows": [["f3", "e5"], ["e1", "e5"], ["c6", "e5", "red"]], "text": "Two white pieces attack e5 and one black piece defends it. **Win the pawn.**", "find": ["f3e5"], "good": "Two against one. If the knight takes back, the rook takes last.", "hint": "Start with the cheaper attacker."},
        {"ask": "Your knight and rook attack a pawn. A pawn defends it. Should you take with the knight?", "options": ["Yes, two attackers beat one defender", "No, I lose a knight for two pawns at most"], "answer": 1, "good": "Counting is not enough: check what each trade costs. A pawn is a very strong defender because it is so cheap."},
    ]},
    {"id": "opening-principles", "name": "Opening principles", "why": "Better than memorizing lines. These get you a good position from any opening.", "practice": ["opening"], "pages": [
        {"text": "Three jobs in the first ten moves: **control the center, develop your pieces, castle.** Every move should do at least one of them."},
        {"fen": "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2", "text": "Move two for White. **Develop a piece and attack something at the same time.**", "find": ["g1f3"], "good": "Nf3 develops, attacks e5 and prepares castling. Three jobs in one move.", "hint": "A knight can attack the pawn on e5."},
        {"ask": "Your bishop is on c4, your knight on f3, and you can castle or bring the queen out to attack a pawn. What now?", "options": ["Queen out, attack first", "Castle"], "answer": 1, "good": "The queen gets chased around early in the game. King first, then action."},
        {"ask": "Which of these breaks a principle?", "options": ["Moving the same knight three times to hunt a pawn", "Castling on move five", "Playing e4 and d4"], "answer": 0, "good": "While one knight hunts, three other pieces sleep. Move each piece once before moving one twice."},
        {"text": "After castling, **connect your rooks**: get the queen off the back rank and put rooks on open or half-open files. Then the opening is over."},
    ]},
    {"id": "fork", "name": "The fork", "why": "The most common way to win a piece at your level.", "practice": ["fork"], "pages": [
        {"text": "A fork attacks **two things at once**. Your opponent can save only one. Knights are the best at it, but every piece can fork, even pawns and kings."},
        {"fen": "r3k3/6p1/8/3N4/8/8/6P1/4K3 w - - 0 1", "text": "**Find the knight fork.**", "find": ["d5c7"], "good": "King and rook at once. The king has to move, and the rook falls.", "hint": "Find a square that attacks e8 and a8 together."},
        {"fen": "6k1/5pp1/7p/2b1n3/8/2P5/3P1PPP/R5K1 w - - 0 1", "text": "**Fork with a pawn.**", "find": ["d2d4"], "good": "Both pieces are worth more than the pawn, and c3 protects it.", "hint": "Two pieces with one empty file between them are asking for it."},
        {"fen": "3r2k1/6pp/8/8/n7/8/4QPPP/6K1 w - - 0 1", "text": "The queen forks by combining a **check** with an attack on a loose piece. **Find it.**", "find": ["e2c4"], "good": "Check first, then collect the knight. Loose pieces are fork targets, so keep yours protected.", "hint": "Give a check that also looks along the rank."},
    ]},
    {"id": "pin", "name": "The pin", "why": "A pinned piece is a weak piece. Attack it again.", "practice": ["pin"], "pages": [
        {"text": "A pinned piece shields something more valuable. If the king is behind it, it **cannot legally move**. Only bishops, rooks and queens can pin."},
        {"fen": "4k3/pp3ppp/8/8/4q3/8/PP3PPP/3R1K2 w - - 0 1", "text": "**Pin the queen to the king.**", "find": ["d1e1"], "good": "The queen cannot leave the file. The best Black can do is trade it for a rook.", "hint": "Queen and king stand on the same file."},
        {"fen": "4k3/pp3ppp/3p4/4n3/8/8/PP3PPP/4R1K1 w - - 0 1", "text": "The knight on e5 is pinned and protected by a pawn. **Pile on with something cheap.**", "find": ["f2f4"], "good": "The knight cannot run. Attack pinned pieces with pawns whenever you can.", "hint": "Attack it with a pawn."},
    ]},
    {"id": "skewer", "name": "The skewer", "why": "A pin in reverse: the valuable piece is in front.", "practice": ["skewer"], "pages": [
        {"text": "In a skewer you attack the more valuable piece. When it moves away, you take what stood behind it."},
        {"fen": "7r/8/8/4k3/8/8/6P1/2B1K3 w - - 0 1", "text": "King and rook share a diagonal. **Skewer them.**", "find": ["c1b2"], "good": "The king must step aside and the rook on h8 falls.", "hint": "Get your bishop onto the long diagonal."},
        {"text": "Train your eye: whenever two enemy pieces stand **on the same line**, ask whether a bishop, rook or queen can reach that line."},
    ]},
    {"id": "discovered", "name": "Discovered attack", "why": "Two threats with one move. Often the strongest move on the board.", "practice": ["discoveredAttack", "doubleCheck"], "pages": [
        {"text": "Move one piece out of the way and the piece behind it attacks. The moving piece can make its own threat, so your opponent faces **two problems at once**."},
        {"fen": "3qk3/8/8/4N3/8/8/4R3/4K3 w - - 0 1", "arrows": [["e2", "e8"]], "text": "Your rook looks at the king through your own knight. **Move the knight where it hurts most.**", "find": ["e5c6"], "good": "The rook gives check, so Black has no time to save the queen.", "hint": "The rook gives the check. Where should the knight go?"},
    ]},
    {"id": "defender", "name": "Remove the defender", "why": "If a target is protected, take the protector.", "practice": ["capturingDefender", "deflection"], "pages": [
        {"text": "A piece with a defender is safe only while the defender stays. Capture it, chase it or lure it away."},
        {"fen": "6k1/pp3ppp/2n5/1B6/3b4/8/PP3PPP/3R2K1 w - - 0 1", "arrows": [["d1", "d4"], ["c6", "d4", "red"]], "text": "The bishop on d4 is protected by the knight. **Remove the defender.**", "find": ["b5c6"], "good": "Now nothing protects d4. Whatever Black does, you win a piece.", "hint": "Which piece is guarding d4?"},
    ]},
    {"id": "back-rank", "name": "Back-rank mate", "why": "One of the most common mates in real games, for and against you.", "practice": ["backRankMate"], "pages": [
        {"fen": "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1", "text": "The king hides behind its pawns, and the pawns become its prison. **Finish it.**", "find": ["d1d8"], "good": "No square to run to, no piece to block.", "hint": "Use the open file."},
        {"ask": "How do you protect yourself against this?", "options": ["Keep the queen next to the king", "Play h3 or h6 when you have a quiet moment", "Never castle"], "answer": 1, "good": "One small pawn move gives the king an escape square. Do it when nothing more urgent is going on."},
    ]},
    {"id": "mating-patterns", "name": "Four mates to know by heart", "why": "If you know the final picture, you find the way there.", "practice": ["mateIn1", "mateIn2", "smotheredMate"], "pages": [
        {"fen": "6k1/5p1p/5PpQ/8/8/8/5PPP/6K1 w - - 0 1", "text": "**Queen with a helper.** The queen lands next to the king, protected by a friend. Here the helper is the pawn on f6.", "find": ["h6g7"], "good": "The king cannot take because f6 protects the queen.", "hint": "Which square next to the king does the pawn guard?"},
        {"fen": "r4rk1/pppq1ppp/8/7Q/8/3B4/PPP2PPP/6K1 w - - 0 1", "text": "**Queen and bishop battery.** Both aim at h7, next to the castled king.", "find": ["h5h7"], "good": "The bishop on d3 guards the queen from far away.", "hint": "Where do queen and bishop meet?"},
        {"fen": "6rk/6pp/8/6N1/8/8/5PPP/6K1 w - - 0 1", "text": "**Smothered mate.** The king has no air at all, so one knight check is enough.", "find": ["g5f7"], "good": "Only a knight can do this. Nobody can block or capture it.", "hint": "One check with the knight."},
        {"fen": "7k/R7/8/8/8/8/8/1R4K1 w - - 0 1", "text": "**The ladder.** One rook holds the seventh rank, the other gives mate.", "find": ["b1b8"], "good": "You will use this one often. Practice it in the endgame section.", "hint": "One rook is already doing its job."},
    ]},
    {"id": "stalemate", "name": "Do not stalemate", "why": "Nothing hurts more than drawing with an extra queen.", "practice": ["endgame"], "pages": [
        {"text": "Stalemate: your opponent is **not in check and has no legal move**. The game is a draw, no matter how far ahead you are."},
        {"fen": "7k/8/6K1/8/8/8/8/5Q2 w - - 0 1", "text": "Be careful: one queen move next to the king is stalemate. **Give mate instead.**", "find": ["f1f8"], "good": "Checkmate. Qf7 would have been stalemate.", "hint": "Every winning move here is a check."},
        {"ask": "You are a queen up and their king is nearly trapped. What do you ask before each move?", "options": ["Do they still have a legal move?", "Can I win another pawn?"], "answer": 0, "good": "If they have no move and it is not check, choose something else."},
    ]},
    {"id": "winning-won", "name": "Winning a won game", "why": "Being ahead is only half the job.", "practice": ["hangingPiece", "endgame"], "pages": [
        {"text": "When you are ahead: **trade pieces, not pawns.** With fewer pieces, your extra one counts for more. Pawns you keep can become queens."},
        {"ask": "You are a knight up. Your opponent offers a queen trade. What do you do?", "options": ["Avoid it, I need my queen to attack", "Accept happily"], "answer": 1, "good": "Every even trade makes your extra knight more important and removes their chances to trick you."},
        {"ask": "You are a rook down. What gives the best practical chance?", "options": ["Trade everything quickly", "Keep pieces on and make threats"], "answer": 1, "good": "Everything turns around when you are behind: avoid trades, complicate, and make your opponent think."},
        {"text": "Practice this under **Trainers → Finish the win**: you get a winning position and must bring it home against a bot."},
    ]},
    {"id": "plans", "name": "What to do when there is nothing to do", "why": "No tactics, no threats. Now what?", "practice": ["quietMove", "advancedPawn"], "pages": [
        {"text": "When there is no tactic, ask: **which of my pieces does the least?** Improve that one. You do not need a grand plan."},
        {"fen": "r5k1/pp3ppp/8/8/8/8/PP3PPP/R5K1 w - - 0 1", "text": "Your rook is sleeping in the corner. **Put it on an open file.**", "find": ["a1d1", "a1c1", "a1e1"], "good": "Rooks need open files. The first one there usually keeps it, and next it wants to reach the seventh rank.", "hint": "Open file: no pawns on it."},
        {"text": "Other reliable plans: centralize a knight on a square no pawn can attack, trade your bad bishop, or push pawns on the side where you have more of them."},
    ]},
    {"id": "thinking-clock", "name": "Using your time", "why": "Long enough games are where improvement happens.", "practice": ["defensiveMove"], "pages": [
        {"text": "Coaches agree: **no bullet while you are improving.** Play 10+5 or 15+10. You need time to run the safety check on every move."},
        {"ask": "You have a move you like after three seconds. What is the best use of the next ten?", "options": ["Play it and save time", "Check what the opponent can do after it"], "answer": 1, "good": "Most blunders are played fast. Ten seconds is cheap."},
        {"text": "After each game, spend five minutes on **one** question: where did it turn? The game review marks that moment for you."},
    ]},
]
