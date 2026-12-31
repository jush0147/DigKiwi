import json, sys
G = json.load(open(sys.argv[1]))['minos']
def cells(k, r):
    w, c = G[k]['width'], [tuple(v) for v in G[k]['coords']]
    for _ in range(r): c = [(w - 1 - x, y) for y, x in c]
    return c
P = 'IJLOSTZ'
print('const int C[7][4][4][2]={' + ','.join('{' + ','.join('{' + ','.join('{%d,%d}' % v for v in cells(k, r)) + '}' for r in range(4)) + '}' for k in P) + '};')
def kicks(k, r, d):
    n = (r + d) % 4
    if d == 2: v = [(0, 0)] + ([] if k == 'O' else [[(1, 0), (0, 1), (-1, 0), (0, -1)][r]])
    else: v = [tuple(v) for v in G[k]['kicks'].get(('>' if d == 1 else '<') + str(n), [[0, 0]])]
    return v
print('const std::vector<std::pair<int,int>> K[7][4][3]={' + ','.join('{' + ','.join('{' + ','.join('{' + ','.join('{%d,%d}' % v for v in kicks(k, r, d)) + '}' for d in (1, 2, 3)) + '}' for r in range(4)) + '}' for k in P) + '};')
