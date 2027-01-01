"""rules.py > FILE   The pieces and kicks of support/guideline.json as plain numbers for solve.cpp."""
import json
from pathlib import Path
M = json.load(open(Path(__file__).parents[2] / 'support/guideline.json'))['minos']
for p in 'IOTSZJL':
    m = M[p]; print(p, m['width'], *m['spawn'], *(v for c in m['coords'] for v in c))
    for k in ('>0', '>1', '>2', '>3', '<0', '<1', '<2', '<3'): v = m['kicks'].get(k, [[0, 0]]); print(len(v), *(x for c in v for x in c))
