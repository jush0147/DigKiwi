"""Rotation boxes and kicks, straight from the repository rules. Order IJLOSTZ."""
import json, pathlib
S = json.loads((pathlib.Path(__file__).parents[2] / 'support/guideline.json').read_text())['minos']
for p in 'IJLOSTZ':
    a, w = S[p]['coords'], S[p]['width']
    for r in range(4):
        print(*(v for c in sorted(a) for v in c))
        for d, sign in [(1, '>'), (-1, '<'), (2, '')]:
            k = [[0, 0]] if p == 'O' else S[p]['kicks'][sign + str((r + d) % 4)] if sign else [(0, 0), [(1, 0), (0, 1), (-1, 0), (0, -1)][r]]
            print(len(k), *(v for q in k for v in q))
        a = [(w - 1 - x, y) for y, x in a]
