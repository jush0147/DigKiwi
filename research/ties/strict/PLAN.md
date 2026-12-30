# Plan (Opus)

2026-12-30T14:30:10Z
Question: how many locks does the best player that sees only Hold, Current and Next-5 need for the first D holes, and what does each further hole cost? #112 bounded the whole game to 169..183 and could not say more, because nothing could be solved exactly on the real board. Now the first 6 to 12 holes can.
Game: the first D holes from an empty board, all D holes shown (a gift, #115: worth about 1 lock in 100 holes), pieces strictly Next-5 with one Hold and the 7-bag rule, real moves, eleven rows. Cost: locks until hole D is dug.
Below: everything known (#386), slope 1.63 a hole. Above: a legal player that draws K futures that fit what it sees, solves each exactly after every move, and takes the move with the lowest mean.
Prediction, before any run: the legal player loses 0.2 at 6 holes, 0.7 at 8, 1.3 at 10 against everything known; slope 8 to 10 about 1.9 a hole.
Meaning if the slope settles near 1.7: a whole game near 170 is possible with Next-5 in principle. Near 1.85: V2 Wide (184.8) is close to the end.

Seen before the 8 and 10 hole runs: 60 games of 6 holes lose 0.15 on average; five games of 8 holes with 8 futures (13 12 11 12 14 against 12 12 11 11 12).
Runs: 6, 8 and 10 holes on the 100 games of #141. All games kept. 12 holes only if 10 takes less than an hour of cloud time.

2026-12-30T16:30Z, added while the ten-hole games were still running (6 and 8 holes seen, 10 holes not): V2 Wide plays the same 100 games, told that the whole game has only 6, 8, 10 or 12 holes (short.py), so that both players want the same thing and see the same (with 6 and 8 holes exactly: all holes are visible). Seen: at 8 holes it needs 0.21 locks more than the solver on 82 games. Question for 10 holes: does the gap keep growing (0.05, 0.21, ...)? Prediction: about 0.45 at 10 holes. If it stays near 0.2, V2 Wide loses only a fixed amount and little is left in Next-5; if it grows by 0.12 a hole, 100 holes would leave about 12 locks.

2026-12-30T20:36Z, after 72 of the 100 ten-hole games: the gap between V2 Wide and the sampling player is 0.05, 0.24, 0.22 at 6, 8, 10 holes, so the prediction of 0.45 looks wrong. But both players judge a move as if all would be known after it, so they may share a blind spot. New: best.cpp works out the true optimum of a legal player (every order of the unseen pieces, no sampling) for up to 6 or 7 holes. Predictions before any 6-hole mean: at 6 holes the best legal play costs 0.08 more than knowing everything, the sampling player 0.12, V2 Wide 0.17. Checked by playing 1000 games that start like the 100 and go on differently (again.py). If the sampling player is within 0.03 of the optimum, its results at 8 and 10 holes can be trusted as nearly the limit.
