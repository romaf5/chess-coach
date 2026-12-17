"""Opening courses. Short lines with the reason behind each move.

Line text is movetext with {comments}; a comment explains the move before it.
`kind`: "main" lines are your repertoire, "punish" lines show how to use a common mistake.
"""

COURSES = [
    {
        "id": "italian",
        "name": "Italian Game",
        "side": "white",
        "against": "1...e5",
        "pitch": "The classic first opening. Every move develops a piece or fights for the center, so it teaches good habits.",
        "plans": [
            "Develop knights and bishop, castle by move 5 or 6.",
            "Build the center slowly with c3 and d3, then push d4 when it is supported.",
            "Keep the bishop on c4 looking at f7, the weakest square near Black's king.",
        ],
        "lines": [
            {
                "id": "quiet",
                "name": "Main line: calm and solid",
                "kind": "main",
                "moves": "e4 {Takes the center and opens lines for the bishop and queen.} e5 Nf3 {Develops and attacks the e5 pawn.} Nc6 Bc4 {Aims at f7, which only the king protects.} Bc5 c3 {Prepares d4 and gives the bishop a retreat square on c2.} Nf6 d3 {Protects e4 so you can finish developing in peace.} d6 O-O {King safe, rook in play. The opening has done its job.} O-O Re1 {Supports the center and frees f1 for the knight tour Nbd2-f1-g3.} a6 Bb3 {Steps back before ...b5 or ...Na5 can bother the bishop.}",
            },
            {
                "id": "two-knights",
                "name": "Two Knights: 3...Nf6",
                "kind": "main",
                "moves": "e4 e5 Nf3 Nc6 Bc4 Nf6 {Black attacks e4 right away.} d3 {The simple answer: guard e4 and keep developing. No theory needed.} Bc5 O-O {Castle first, decide on plans later.} d6 c3 {The same setup as the main line. Learn one structure, use it everywhere.} O-O Re1 a6 Bb3",
            },
            {
                "id": "philidor",
                "name": "Against 2...d6 (Philidor)",
                "kind": "main",
                "moves": "e4 e5 Nf3 d6 {Solid but passive: it locks in Black's own bishop.} d4 {Black gave you the center, so take it.} exd4 Nxd4 {Your knight stands proudly in the middle.} Nf6 Nc3 {Protects e4 and develops.} Be7 Be2 {Simple development, ready to castle.} O-O O-O",
            },
            {
                "id": "petrov",
                "name": "Against 2...Nf6 (Petrov)",
                "kind": "main",
                "moves": "e4 e5 Nf3 Nf6 {Black counterattacks instead of defending.} Nxe5 {Take it, but remember the next move.} d6 Nf3 {Back to safety.} Nxe4 d4 {Center first, then chase the knight with Bd3.} d5 Bd3 {Develops and questions the knight on e4.} Nc6 O-O Be7 Re1 {The rook joins the pressure on e4.}",
            },
            {
                "id": "damiano",
                "name": "Punish 2...f6 (Damiano)",
                "kind": "punish",
                "moves": "e4 e5 Nf3 f6 {A common beginner move. It weakens the king and takes the knight's best square.} Nxe5 {A real sacrifice: the king is too exposed.} fxe5 Qh5+ {The point. The king's diagonal is wide open.} Ke7 Qxe5+ {A pawn back with check, and the hunt continues.} Kf7 Bc4+ {Every move comes with check, so Black never gets to breathe.}",
            },
        ],
    },
    {
        "id": "e4-others",
        "name": "1.e4 against everything else",
        "side": "white",
        "against": "c5, e6, c6, d5",
        "pitch": "One simple, sound answer to each reply that is not 1...e5, chosen so you rarely need to memorize anything.",
        "plans": [
            "Put a second pawn in the center as soon as Black allows it.",
            "When you gain space with e5, keep the center closed and attack on the kingside.",
            "Develop with tempo: attack the early queen or knight while bringing out pieces.",
        ],
        "lines": [
            {
                "id": "sicilian",
                "name": "Sicilian: the c3 system",
                "kind": "main",
                "moves": "e4 c5 {The most popular reply. Black fights for d4 from the side.} c3 {You want d4 with a pawn ready to recapture. This avoids a mountain of theory.} d5 exd5 Qxd5 d4 {A strong center, and Black's queen is already out.} Nf6 Nf3 {Develop. The queen cannot be chased by Nc3 yet, so stay patient.} e6 Bd3 {Points at h7.} Nc6 O-O",
            },
            {
                "id": "sicilian-nf6",
                "name": "Sicilian c3: 2...Nf6",
                "kind": "main",
                "moves": "e4 c5 c3 Nf6 {Attacks e4 at once.} e5 {Gain space and kick the knight.} Nd5 d4 cxd4 Nf3 {Develop first; the d4 pawn will not run away.} Nc6 cxd4 {Now you have the big center you wanted.} d6 Bc4 {Attacks the knight in the middle.}",
            },
            {
                "id": "french",
                "name": "French: Advance",
                "kind": "main",
                "moves": "e4 e6 d4 {Two pawns in the center.} d5 e5 {Gains space and shuts in the bishop on c8.} c5 c3 {Keeps the pawn chain together: d4 is its base.} Nc6 Nf3 {Guards d4 again.} Qb6 a3 {Takes b4 away and plans b4 yourself.} Nh6 b4 {Space on the queenside too.}",
            },
            {
                "id": "caro",
                "name": "Caro-Kann: Advance",
                "kind": "main",
                "moves": "e4 c6 d4 d5 e5 {Space again. The same idea as against the French.} Bf5 Nf3 {Simple development.} e6 Be2 {A modest square, and you castle next.} c5 Be3 {Supports d4 under pressure.} cxd4 Nxd4 {Your knight lands in the center and hits the bishop.} Ne7 O-O {Safe king, more space.}",
            },
            {
                "id": "scandinavian",
                "name": "Scandinavian: 1...d5",
                "kind": "main",
                "moves": "e4 d5 exd5 {Just take it.} Qxd5 Nc3 {Develops and attacks the queen: a free move.} Qa5 d4 {Claims the center while the queen sits on the edge.} Nf6 Nf3 {Natural development.} c6 Bc4 {Every piece gets a good square without effort.} Bf5 Bd2 {Hints at Nd5 or Nb5 tricks against the queen.}",
            },
            {
                "id": "pirc",
                "name": "Pirc / Modern: ...d6 and ...g6",
                "kind": "main",
                "moves": "e4 d6 d4 {Black lets you have the center. Accept.} Nf6 Nc3 {Guards e4.} g6 Nf3 {Calm development. No need to rush an attack.} Bg7 Be2 O-O O-O {A healthy lead in space with a safe king.}",
            },
        ],
    },
    {
        "id": "london",
        "name": "London System",
        "side": "white",
        "against": "almost anything",
        "pitch": "If you prefer 1.d4: the same setup against nearly everything. Easy to learn, hard to lose quickly.",
        "plans": [
            "Build the pyramid: pawns on d4, e3 and c3.",
            "The dark bishop goes to f4 before e3 closes the door.",
            "Bd3, Nbd2, Nf3, castle. Then plant a knight on e5 and attack the king.",
        ],
        "lines": [
            {
                "id": "main",
                "name": "The setup",
                "kind": "main",
                "moves": "d4 {Controls e5 and c5.} d5 Bf4 {Out before e3, otherwise it gets locked in.} Nf6 e3 {Supports d4 and opens the other bishop.} e6 Nf3 {Watches e5, a future home for the knight.} c5 c3 {The pyramid is complete: d4 is rock solid.} Nc6 Nbd2 {Supports e4 and keeps the c-pawn free to recapture.} Bd6 Bg3 {If Black trades, hxg3 opens the h-file for your rook.} O-O Bd3 {Aims at h7.}",
            },
            {
                "id": "qb6",
                "name": "Against the early ...Qb6",
                "kind": "main",
                "moves": "d4 d5 Bf4 c5 e3 Nc6 c3 Qb6 {Hits b2, the pawn your bishop left behind.} Qb3 {The easiest answer: offer a queen trade.} c4 Qc2 {Step back. Black has released the pressure on d4.} Bf5 {It looks like the queen must run again. It does not.} Qxf5 {Take the bishop! Black can only win the rook by leaving everything else behind.} Qxb2 Qxd5 {Grab the center pawn too. Your queen now eyes the king and b7.} Qxa1 Qb5 {Threatens b7 and the rook behind it, while Black's queen is stuck in the corner.}",
            },
            {
                "id": "kid",
                "name": "Against ...g6 setups",
                "kind": "main",
                "moves": "d4 Nf6 Bf4 g6 Nf3 {Same setup, just a different defense.} Bg7 e3 d6 h3 {Gives the bishop a hideout on h2 if a knight attacks it.} O-O Be2 {Here e2 is enough: g6 blocks the view to h7.} Nbd7 O-O",
            },
        ],
    },
    {
        "id": "black-e5",
        "name": "1...e5 against 1.e4",
        "side": "black",
        "against": "1.e4",
        "pitch": "The most recommended reply for improving players. You get equal space and clear development.",
        "plans": [
            "Meet every threat by developing a piece where possible.",
            "Castle early: most losses at this level come from a king stuck in the center.",
            "Push ...d5 when you can do it safely. It usually frees your whole position.",
        ],
        "lines": [
            {
                "id": "italian",
                "name": "Against the Italian",
                "kind": "main",
                "moves": "e4 e5 {Your share of the center.} Nf3 Nc6 {Defends e5 and develops.} Bc4 Bc5 {Mirror development. It also watches d4.} c3 Nf6 {Attacks e4 and prepares to castle.} d3 d6 {Supports e5 and opens the c8 bishop.} O-O O-O {King safe. You are fine.} Re1 a6 {Gives the bishop a home on a7.} Bb3 Ba7 {Out of reach of a later d4.}",
            },
            {
                "id": "ng5",
                "name": "Against the Fried Liver try (4.Ng5)",
                "kind": "main",
                "moves": "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 {White attacks f7 twice. This scares many players, but you have a clear answer.} d5 {Block the bishop. This is the move to remember.} exd5 Na5 {Do not take on d5! Attack the bishop instead.} Bb5+ c6 {Give a pawn, gain time.} dxc6 bxc6 {The bishop is attacked again.} Be2 h6 {And now the knight has to run. You are a pawn down with active play.} Nf3 e4 {Gains more space and more time.}",
            },
            {
                "id": "scholars",
                "name": "Against Scholar's Mate tries",
                "kind": "punish",
                "moves": "e4 e5 Bc4 {Aims at f7.} Nc6 {Develop and protect e5.} Qh5 {Threatens mate on f7.} g6 {Blocks and attacks the queen.} Qf3 {Threatens mate again.} Nf6 {Blocks with development. White's queen has wasted two moves.} Ne2 Bg7 {Ready to castle.} d3 d6 {Solid. You are ahead in development.}",
            },
            {
                "id": "scotch",
                "name": "Against the Scotch",
                "kind": "main",
                "moves": "e4 e5 Nf3 Nc6 d4 exd4 {Take. Holding e5 would only cause trouble.} Nxd4 Nf6 {Develops and attacks e4.} Nc3 Bb4 {Pins the knight, so e4 is loose again.} Nxc6 bxc6 {Take towards the center.} Bd3 d5 {The freeing move. You are completely equal.} exd5 cxd5 O-O O-O",
            },
            {
                "id": "ruy",
                "name": "Against the Ruy Lopez",
                "kind": "main",
                "moves": "e4 e5 Nf3 Nc6 Bb5 a6 {Ask the bishop what it wants.} Ba4 Nf6 {Develop and hit e4.} O-O Be7 {Simple and safe. Castle next.} Re1 b5 {Now e5 really was threatened, so chase the bishop first.} Bb3 d6 {Supports e5.} c3 O-O {A classic position. You have no problems.}",
            },
            {
                "id": "kings-gambit",
                "name": "Against the King's Gambit",
                "kind": "main",
                "moves": "e4 e5 f4 exf4 {Accept the pawn.} Nf3 d6 {Takes e5 away from the knight and keeps the option of ...g5.} d4 g5 {Holds the extra pawn.} Bc4 Bg7 {Covers the long diagonal and the king.} O-O h6 {Keeps the pawn chain together.}",
            },
            {
                "id": "vienna",
                "name": "Against the Vienna",
                "kind": "main",
                "moves": "e4 e5 Nc3 Nf6 {Best: develops and prepares ...d5.} f4 d5 {Strike back in the center. Do not take on f4.} fxe5 Nxe4 {Your knight is strong in the middle.} Nf3 Be7 {Develop and castle.} d4 O-O",
            },
        ],
    },
    {
        "id": "caro-kann",
        "name": "Caro-Kann",
        "side": "black",
        "against": "1.e4",
        "pitch": "An alternative to 1...e5. Very solid, with few early traps to fall into.",
        "plans": [
            "Play ...d5 on move two with a pawn behind it.",
            "Bring the light bishop out before ...e6.",
            "Break with ...c5 once your pieces are developed.",
        ],
        "lines": [
            {
                "id": "advance",
                "name": "Advance: 3.e5",
                "kind": "main",
                "moves": "e4 c6 {Prepares ...d5 with support.} d4 d5 {Challenges e4.} e5 Bf5 {The whole point of the opening: this bishop gets out.} Nf3 e6 {Now the door can close.} Be2 Nd7 {Develop first. The knight supports ...c5 later.} O-O Ne7 {The f6 square is taken by a pawn, so e7 it is.} Nbd2 h6 {Gives the bishop a safe retreat on h7.} Nb3 Qc7 {Connects your pieces and keeps ...c5 in reserve.}",
            },
            {
                "id": "classical",
                "name": "Classical: 3.Nc3",
                "kind": "main",
                "moves": "e4 c6 d4 d5 Nc3 dxe4 {Releases the tension and simplifies.} Nxe4 Bf5 {Develops with an attack on the knight.} Ng3 Bg6 {Step back, stay on the diagonal.} h4 h6 {Makes a hole for the bishop.} Nf3 Nd7 {Stops Ne5.} h5 Bh7 Bd3 Bxd3 {Trade it: the bishop has done its job.} Qxd3 e6",
            },
            {
                "id": "exchange",
                "name": "Exchange: 3.exd5",
                "kind": "main",
                "moves": "e4 c6 d4 d5 exd5 cxd5 {Equal pawns, easy development.} Bd3 Nc6 {Attacks d4.} c3 Nf6 {Natural.} Bf4 Bg4 {Out before ...e6, as always.} Qb3 Qd7 {Covers b7 and the bishop.}",
            },
        ],
    },
    {
        "id": "black-d4",
        "name": "Against 1.d4 and the rest",
        "side": "black",
        "against": "1.d4, 1.c4",
        "pitch": "One solid setup with ...d5, ...e6 and ...Nf6 that works against the Queen's Gambit, the London and the English.",
        "plans": [
            "Hold d5: it keeps White from owning the center.",
            "Develop in order: knight f6, bishop e7, castle.",
            "Free your game with ...c5 once you are castled.",
        ],
        "lines": [
            {
                "id": "qgd",
                "name": "Queen's Gambit Declined",
                "kind": "main",
                "moves": "d4 d5 {Claim your half of the center.} c4 e6 {Support d5. Taking on c4 just gives White the center.} Nc3 Nf6 {Another guard for d5.} Bg5 Be7 {Breaks the pin.} e3 O-O {King safe.} Nf3 h6 {Asks the bishop to decide.} Bh4 b6 {The light bishop will shine on b7.}",
            },
            {
                "id": "london",
                "name": "Against the London",
                "kind": "main",
                "moves": "d4 d5 Bf4 Nf6 e3 c5 {Hit the center at once.} c3 Nc6 {More pressure on d4.} Nf3 e6 Nbd2 Bd6 {Offer to trade White's favorite bishop.} Bg3 O-O {Comfortable.} Bd3 b6 {The other bishop goes to b7.}",
            },
            {
                "id": "english",
                "name": "Against the English (1.c4)",
                "kind": "main",
                "moves": "c4 e5 {Take the center White left alone.} Nc3 Nf6 Nf3 Nc6 {Natural squares.} g3 d5 {Open the center while White is still developing.} cxd5 Nxd5 Bg2 Nb6 {Avoids a trade on d5 and takes the sting out of the long diagonal.} O-O Be7",
            },
            {
                "id": "early-queen",
                "name": "Against an early queen (2.Qd3)",
                "kind": "punish",
                "moves": "d4 d5 Qd3 {The queen has no business here yet.} Nf6 {Develop. Do not hunt the queen with pawns.} Nc3 c5 {Strike the center at once: the queen on d3 is in the way of White's own bishop.} Nf3 Nc6 {More pressure on d4.} e3 e6 {Opens the bishop.} Be2 Be7 O-O O-O {Comfortable. White's queen will have to move again.}",
            },
        ],
    },
    {
        "id": "traps",
        "name": "Traps you will meet",
        "side": "both",
        "against": "everyone under 1200",
        "pitch": "Know these so you never fall for them, and punish them when they miss. Do not base your play on them.",
        "plans": [
            "Before grabbing a free pawn, ask why it is free.",
            "When the queen comes out early, defend with a developing move.",
            "A pinned piece can still move if the threat behind it is bigger.",
        ],
        "lines": [
            {
                "id": "fried-liver",
                "name": "Fried Liver: punish 5...Nxd5",
                "side": "white",
                "kind": "punish",
                "moves": "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 {The natural recapture, and a mistake.} Nxf7 {The king is dragged into the open.} Kxf7 Qf3+ {Attacks the king and the knight on d5.} Ke6 {The only way to hold the knight.} Nc3 {Piles up on the pinned knight. White has a dangerous attack against a king in the open.}",
            },
            {
                "id": "legal",
                "name": "Légal's Mate",
                "side": "white",
                "kind": "punish",
                "moves": "e4 e5 Nf3 d6 Bc4 Bg4 Nc3 g6 {Black thinks the knight is pinned to the queen.} Nxe5 {It can move anyway.} Bxd1 {Greedy.} Bxf7+ Ke7 Nd5# {Three minor pieces deliver mate while the queen is still on sale.}",
            },
            {
                "id": "shilling",
                "name": "Blackburne Shilling: do not take e5",
                "side": "white",
                "kind": "punish",
                "moves": "e4 e5 Nf3 Nc6 Bc4 Nd4 {Bait: the e5 pawn looks free, but Nxe5 runs into ...Qg5.} Nxd4 {Just trade. Black has moved the same knight twice for nothing.} exd4 O-O {Safe king, better development, no tricks.}",
            },
            {
                "id": "englund",
                "name": "Englund Gambit: 1.d4 e5",
                "side": "white",
                "kind": "punish",
                "moves": "d4 e5 dxe5 {Take it.} Nc6 Nf3 {Guards the pawn.} Qe7 Bf4 {Guards it again, but watch b2.} Qb4+ Bd2 {Best square.} Qxb2 Nc3 {The key move. Bc3 would lose to ...Bb4.} Bb4 Rb1 {Kicks the queen. It only has a3.} Qa3 Nd5 {Attacks the bishop and eyes the fork on c7.} Bxd2+ Qxd2 {Everything is protected, and Nxc7+ is still coming.}",
            },
            {
                "id": "stafford",
                "name": "Stafford Gambit: stay calm",
                "side": "white",
                "kind": "punish",
                "moves": "e4 e5 Nf3 Nf6 Nxe5 Nc6 {Black gives a pawn for tricks.} Nxc6 dxc6 d3 {Solid. Protects e4 and keeps things closed.} Bc5 Be2 {Takes the sting out of ...Ng4. Do not play Bg5 here: it loses to ...Nxe4.} Ng4 Bxg4 {Remove the attacker.} Qh4 g3 {Everything is covered.} Qxg4 Qxg4 {Trade queens: the tricks are over and you are a pawn up.} Bxg4",
            },
            {
                "id": "scholars-black",
                "name": "Scholar's Mate: stop 2.Qh5",
                "side": "black",
                "kind": "punish",
                "moves": "e4 e5 Qh5 {Attacks e5 and eyes f7.} Nc6 {Protect e5 with development. Not ...g6, which loses the rook to Qxe5+.} Bc4 {Now mate on f7 is threatened.} g6 {Now this is right.} Qf3 Nf6 {Blocks f7 and develops.} Qb3 {One more try at f7.} Nd4 {Ignore it and counterattack the queen.}",
            },
        ],
    },
]
