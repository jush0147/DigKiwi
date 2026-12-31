# How low can a player go that sees only Hold, Current and Next-5? Short games (Opus)

Offline. The first 6, 8 or 9 holes from an empty board, and the game ends there. All of these holes are on the screen from the start, so the only thing unknown is the pieces beyond Next-5. Cost: locks until the last hole is dug.

## Result

Locks more than the known minimum, V2 Wide 48 Net (the player in use), 95% by whole starts (100 starts):

| Holes | Games | In all | Not knowing the pieces | Avoidable |
|---:|---:|---:|---:|---:|
| 6, exact | 990 | 0.203 [0.152, 0.257] | 0.108 [0.084, 0.135] | **0.095 [0.051, 0.145]** |
| 8 | 400 | 0.613 [0.517, 0.715] | at most 0.465 [0.388, 0.550] | **at least 0.147 [0.058, 0.237]** |
| 9 | 397 | 0.889 [0.764, 1.020] | at most 0.776 [0.651, 0.909] | at least 0.113 [-0.018, 0.241] |

At five holes not knowing costs 0.017 [0.008, 0.027] (exact). Three nine-hole games (981048.00, 981076.00, 981077.00) were not finished after more than an hour each; V2 Wide 48 Net needs 15, 17 and 17 locks on them, the known minimum 15, 15 and 14. Whatever the legal player does there between the minimum and 22 locks moves the last number by less than 0.05.

* **known**: fewest locks with everything known (`long/front.cpp`, #386).
* **limit**: a player that sees only what the game shows, draws 32 futures spread evenly over all orders of the unseen pieces, solves each after every possible move and takes the lowest mean. It is a real legal player, so the best legal play is at least this good: "not knowing" is at most the third column, "avoidable" at least the fourth.
* **exact** (five and six holes, `best.cpp`): the true best legal play, every order of the unseen pieces weighed.

What follows:

1. Not knowing the pieces costs next to nothing at five holes, 0.11 at six, and at most 0.47 at eight and 0.78 at nine. It grows faster than the number of holes at these lengths.
2. V2 Wide 48 Net leaves something on the table that is not bad luck: 0.10 locks at six holes (exact), at least 0.15 at eight. At nine holes the interval touches zero.
3. That part does not clearly grow with the number of holes (last lines of `results/gap.txt`), so part of it may be a fixed cost of ending the game, which a whole game pays once. It must not be multiplied up to 100 holes.

## What it does not say

* Nothing here is a whole game. In a whole game the player prepares later holes; V2 Wide 48 Net needs 17.9 locks for the first ten holes of a whole game and 16.3 when the game ends there.
* The limit is only an upper bound on the best legal play. At six holes it is 0.03 above the truth; at eight and nine it is probably further off, so the avoidable part is probably larger than shown.
* From nine holes on a sampling player with 32 futures becomes noisy, and no proof of the optimum exists beyond six.

## Checks

* `best.cpp` and the known answers use the landing rules of #386, not the short landing table that #397 found incomplete.
* No game of the legal player is shorter than the known minimum, on any of the draws. No top-outs.
* 54 nine-hole games were played both in the cloud and here: same locks, same number of states.
* V2 Wide is told that the game has 6, 8 or 9 holes left, so both want the same thing.

## All runs

* First run (`results/first`): 100 games, 16 or 12 drawn futures. 6 holes 100 games, 8 holes 98, 10 holes 73 of 100 (the long ones did not finish, so the ten-hole mean is not used). Gap of V2 Wide 48 Net to it: 0.03, 0.07, 0.16, none clear. At 96 games the gap at eight holes read 0.21; the last two, the hardest, were then played with the search cut off early and took 17 and 22 locks where V2 Wide 48 Net took 14 and 13. The limit above has every start with four draws and nothing left out for being hard.
* `cut7`, `cut8`: a run whose searches were cut off too early. It plays 0.13 locks worse at eight holes than the limit on the same games, so it says nothing about the limit. 514 and 777 of 1000 games.
* Predictions in PLAN.md: 0.08 for the exact price at six holes (0.108 found), 0.12 for the sampling player (0.135), 0.17 for V2 Wide (0.21). For the first run 0.2, 0.7 and 1.3 at 6, 8 and 10 holes (0.12 at six; at most 0.47 at eight).

`python3 gap.py` prints every number here from `results/`. Data: `results/FILES.md`.
