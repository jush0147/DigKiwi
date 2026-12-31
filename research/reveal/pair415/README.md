# Check of #415 (Astra 2), Opus

[#415](https://github.com/jush0147/DigKiwi/issues/415) says that on one board (15/137 of #352, already filled up) the first new hole alone and the second alone are worth nothing to the first lock, and both together are. Solved again with a program of its own. Before writing it I had read `ORDER.md`, `METHOD.md`, `order.py`, the first half of `pair.py` and the summary of the results, so this is not a blind check. The ordinary rows, holes and pieces come from `ORDER.md`, the rows before the fill-up from `pair.py`. None of its code or evidence is run or read by the program. Shapes and kicks come from `support/guideline.json`, so an error in those would be shared. The board itself was not rebuilt from the first piece of the game.

```
python3 shapes.py ../../../support/guideline.json > shapes.h
g++ -O2 -fopenmp -std=c++17 -o pair pair.cpp
./pair > worlds.txt        # 324 worlds: A, B, last piece, the first locks that can still win (piece, four cells as row * 10 + column)
./pair ways > ways.txt     # the 65 ways to fill up: worlds won, piece, ordinary rows after it
python3 sum.py
```

Same as the issue: 112 of 324 worlds can be done; best first lock 108 when it sees nothing, U, A and U, or B and U, 112 when it sees A and B, or only whether B = 7 and A is 4, 5 or 6; O at the far left wins 34, at the far right 108 and misses the same four worlds; the first locks for (4, 7), (4, 0) and (0, 7) with U = O; 14 different first locks win somewhere; of the 65 ways to fill up the next best wins 68.
