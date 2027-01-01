"""check_sim.py GIT_DIR COMMIT DIR N   Follows N recorded games with sim.py, lock by lock: the board, Hold, the previews and the bag have to come out as recorded."""
import gzip, json, subprocess, sys
from sim import *
G, C, D, N = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]); names = [x for x in subprocess.run(['git', '-C', G, 'ls-tree', '-r', '--name-only', C, D], capture_output=True, text=True, check=True).stdout.split() if x.endswith('.jsonl.gz')][:N]; locks = 0
for name in names:
    L = [json.loads(x) for x in gzip.decompress(subprocess.run(['git', '-C', G, 'show', f'{C}:{name}'], capture_output=True, check=True).stdout).splitlines()]; L = [x for x in L if 'observation' in x]
    for a, b in zip(L, L[1:]):
        o, n = a['observation'], b['observation']
        if o['hold'] is None: continue
        assert n['next'][-1] in bag_left(o) and len(bag_left(o)) == bin(b['mask']).count('1') % 7 + 1, (name, o['locked'], bag_left(o), b['mask']); r = n['rows'][:n['garbage_rows']]; come = []
        # the rows that come up go under the old ones, the last of them at the bottom
        got = lock(o, a['decision'], n['next'][-1], lambda last: come.append(0) or 0); k = len(come); order = [(1023 ^ x).bit_length() - 1 for x in r[:k]][::-1]; it = iter(order); got = lock(o, a['decision'], n['next'][-1], lambda last: next(it))
        assert got == {key: n[key] for key in got}, (name, o['locked'], got, n); locks += 1
print(f'{len(names)} games, {locks} locks: all as recorded')
