Offline results, not live. Report: ../README.md. Numbers: `python3 ../gap.py`.

Games: `../../long/games/e6.in` (100 starts), and draws of them from `python3 ../again.py ../../long/games/e6.in 10 1` (same holes, same six pieces seen at the start, later pieces drawn anew). Six holes: all 1000 draws. Eight and nine holes: draws .00 to .03 of each start, 400 games; three of the nine-hole games are not finished in limit9 (see the report).

- `best5.csv`, `best6.csv`: best.cpp. id, holes, mean of the fewest locks with everything known, mean of the best legal play, positions, states, seconds. Every order of the unseen pieces is weighed. Six holes: 99 of 100 games, 981069 is not finished.
- `known6.csv`, `known8.csv`, `known9.csv`: `long/front.cpp rise`. Sixth column: fewest locks with everything known.
- `limit6.csv`, `limit8.csv.gz`, `limit9.csv.gz`: strict.cpp with QUICK=1 BOUND=100 EVEN=1 and 32 futures; at most 20,000 states a move and a number of locks and 5 million a move (six holes), 100,000 and 20 million (eight, nine). id, holes, locks, own estimate of the loss, searches cut, states, seconds, log.
- `even64_6.csv.gz`: strict.cpp with BOUND=300 EVEN=1 and 64 futures, without QUICK.
- `cut7.csv.gz`, `cut8.csv.gz`: 32 futures without QUICK, 20,000 and 5 million: cut off too early, and out of time.
- `v2wide48net*.txt` (the player in use: `--strategy wide_v2 --samples 4 --leaf`), `v2wide*.txt` (`--strategy wide_v2`, 12 futures, no net): from short.py, on the 1000 draws. id, holes, locks at each dig.
- `first/`: the first run on the 100 games of e6, e8, e10, with 16 (ten holes: 12) futures drawn one by one. 98 of 100 games at eight holes, 73 at ten. The V2 Wide files hold whole games too (100 holes, first twelve digs).
