"""make.py DECIDE GIT_DIR COMMIT DIR PART PARTS R:PLAYS.. > FILE   Boards near a target, for solve.cpp.
Recorded games of V2 Wide supply the first board with R rows left. The target is set twelve locks later, as in #331, and the player goes for it through PLAYS drawn futures, until at most eight locks are left
and all garbage is in view. `dead` stands for a future that can't make it any more by then (more rows than locks, or the player's Bound says so)."""
import gzip, random, sys
from sim import *
D, G, C, DIR, PART, PARTS = *sys.argv[1:5], int(sys.argv[5]), int(sys.argv[6]); stops = [tuple(map(int, x.split(':'))) for x in sys.argv[7:]]; AHEAD, LAST = 12, 8; P = Player(D, '--samples', '4', '--leaf')
git = lambda *a: subprocess.run(['git', '-C', G, *a], capture_output=True, check=True).stdout
names = sorted(x for x in git('ls-tree', '-r', '--name-only', C, DIR).decode().split() if x.endswith('.jsonl.gz'))
for name in names[PART::PARTS]:
    L = [json.loads(x) for x in gzip.decompress(git('show', f'{C}:{name}')).splitlines()]; L = [x['observation'] for x in L if 'observation' in x]; game = name.split('/')[-3] + '/' + name.split('/')[-1].split('.')[0]
    for rows, plays in stops:
        start = next((o for o in L if o['remaining'] <= rows), None)
        if start is None or start['remaining'] != rows: continue
        for play in range(plays):
            i = f'{game}:{rows}:{play}'; rng = random.Random('last ' + i); o = start; goal = o['locked'] + AHEAD
            while True:
                left = goal - o['locked']
                if o['remaining'] > left: print(i, 'dead'); break
                if left <= LAST and o['garbage_rows'] == o['remaining']: print(i, left, o['remaining'], o['hold'], o['current'] + ''.join(o['next']), ''.join(bag_left(o)), *o['rows'][:16], o['locked']); break
                d = P.ask(o, goal)
                if d['action'] != 'play': print(i, 'dead'); break
                o = lock(o, d, rng.choice(bag_left(o)), lambda last: hole(rng, last))
    sys.stdout.flush()
