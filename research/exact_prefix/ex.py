"""Resumable exact runs: exact.csv (answers) and check.csv (the known play survives the pruning). One seed at a time."""
import os, subprocess
from concurrent.futures import ThreadPoolExecutor
os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/results")
env = {**os.environ, 'OMP_NUM_THREADS': '1'}
def seen(f): return {tuple(l.split(',')[:2]) for l in open(f)} if os.path.exists(f) else set()
def one(j):
    l, n, f, e = j
    r = subprocess.run(['nice', '-n', '2', '../exact', 'shapes.txt', str(n), '30000000'], input=l, capture_output=True, text=True, env={**env, **e}, check=True).stdout
    with open(f, 'a') as o: o.write(r)
jobs = [(l, n, f, e) for f, e, N in (('exact.csv', {}, (6, 8, 10)), ('check.csv', {'CHECK': '1'}, (6, 8)), ('exact.csv', {}, (12,))) for n in N for s in [seen(f)] for l in open(f'e{n}.in') if (l.split()[0], str(n)) not in s]
with ThreadPoolExecutor(3) as ex: list(ex.map(one, jobs))
