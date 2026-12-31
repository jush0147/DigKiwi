Offline results, not live. Work in progress, no conclusion published yet (2026-12-31).

Games: `../../long/games/e6.in` (100 starts), and 1000 draws of them from `python3 ../again.py ../../long/games/e6.in 10 1` (same holes, same six pieces seen at the start, later pieces drawn anew).

- `best5.csv`, `best6.csv`: best.cpp. id, holes, mean of the fewest locks with everything known, mean of the best legal play, positions, states, seconds. Every order of the unseen pieces is weighed. Six holes: 99 of 100 games, 981069 is not finished.
- `known6.csv`: long/front.cpp rise, on the 1000 draws. Sixth column: fewest locks with everything known.
- `v2wide6.txt`, `stronger6.txt`: V2 Wide, and the same with `--samples 4 --leaf`, on the 1000 draws, told that the game has six holes. id, holes, locks at each dig.
- `even64_6.csv`: strict.cpp with 64 evenly spread futures. id, holes, locks, own estimate of the loss, searches cut, states, seconds, log.
