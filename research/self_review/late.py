"""Full nine-line delayed disclosure, paired new continuations on archived starts."""
import gzip
import json
import random
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

from audit import HERE, ROOT, cpu

ARMS = ('natural', 'true', 'late')


def jobs():
    for n in range(0, 24, 4):
        with gzip.open(HERE.parent/f'paired_refill/data/batch{n}.jsonl.gz') as f:
            for line in f:
                g = json.loads(line)
                req = dict(seed=g['seed'], stage=g['stage'], roll=[t['inputs'] for t in g['roll']],
                           world=14227001001+g['i'], arm='screen', finite_only=True)
                yield g['i'], req, g['arms'][0]['entry']


def run(job):
    (_, req, entry), arm = job
    options = {} if arm == 'natural' else dict(late_view=arm == 'late')
    result = json.loads(subprocess.check_output([
        'prlimit', '--cpu=12:12', '--', ROOT/'target/release/examples/full_cheese', '--projection'],
        input=json.dumps(dict(req, **options)), text=True, cwd=ROOT, timeout=90))
    check(result, entry)
    return result


def check(result, entry):
    assert result['entry'] == entry == result['finite'][0]['before']
    rem = 9
    for t in result['finite']:
        before = t['before']
        assert before['garbage'] == rem and len(before['current_and_next_five']) == 6
        empty = not before['hold'] and t['inputs'][0] == 'Hold'
        assert empty == bool(t['after_empty_hold'])
        if empty:
            reveal = t['after_empty_hold']
            assert reveal['current_and_next_five'][:5] == before['current_and_next_five'][1:]
            assert reveal['revealed'] == before['revealed']+1
        assert t['inputs'][-1] == 'HD' and t['added'] == 0
        rem -= t['dug']
    assert rem == 0 and not result['continuation']


def batch(lo, hi):
    sources = list(jobs())[lo:hi]
    start = cpu()
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(run, [(s, arm) for s in sources for arm in ARMS]))
    secs = cpu()-start
    print(lo, hi, 'CPU', secs, flush=True)
    with gzip.open(HERE/f'data/late{lo}.jsonl.gz', 'wt') as f:
        for j, (i, req, _) in enumerate(sources):
            r = dict(i=i, req=req, arms=dict(zip(ARMS, results[3*j:3*j+3])))
            print(json.dumps(r), file=f)
    return secs


def analyze():
    rows = []
    for lo in (0, 4):
        with gzip.open(HERE/f'data/late{lo}.jsonl.gz') as f:
            rows.extend(map(json.loads, f))
    assert len(rows) == 24
    for r, (i, req, entry) in zip(rows, jobs()):
        assert r['i'] == i and r['req'] == req
        for arm in ARMS:
            check(r['arms'][arm], entry)

    def turns(r, arm):
        return r['arms'][arm]['finite']

    for arm in ARMS:
        ns = [len(turns(r, arm)) for r in rows]
        print(arm, mean(ns), sum(n<=13 for n in ns), sorted(Counter(ns).items()),
              'seconds', sum(t['performance']['cpu_ns'] for r in rows for t in turns(r, arm))/1e9,
              'peak KiB', max(r['arms'][arm]['rss'] for r in rows))
    # Post-hoc accounting only. Both arms continue all the way to zero.
    def split(r, arm):
        ts = turns(r, arm)
        k = next(j for j, t in enumerate(ts) if t['before']['garbage'] == 4)
        return (k, len(ts)-k, ts[k-1]['ordinary_cells_after'],
                sum(t['lines']-t['dug'] for t in ts[:k]),
                sum(t['lines']-t['dug'] for t in ts),
                ts[-1]['ordinary_cells_after'])

    for same in (None, True, False):
        group = [r for r in rows if same is None or
                 (turns(r, 'true')[0]['inputs'] == turns(r, 'late')[0]['inputs']) == same]
        for arm in ('true', 'late'):
            stages = list(zip(*(split(r, arm) for r in group)))
            print('same opener', same, len(group), arm, 'to 4 / from 4 / cells / skims to 4 / total skims / exit cells', list(map(mean, stages)))
    for a, b in [('late', 'true'), ('true', 'natural'), ('late', 'natural')]:
        diffs, first, locks = [], [], []
        for r in rows:
            ta, tb = turns(r, a), turns(r, b)
            diffs.append(len(ta)-len(tb))
            for k, (x, y) in enumerate(zip(ta, tb)):
                assert x['before'] == y['before']
                if x['inputs'] != y['inputs']:
                    first.append(x['before']['garbage'])
                    assert first[-1] > 4
                    locks.append(k+1)
                    break
            else:
                assert len(ta) == len(tb)
        rng = random.Random(14227)
        boot = sorted(sum(rng.choices(diffs, k=24))/24 for _ in range(10000))
        print(a, '-', b, mean(diffs), [boot[249], boot[9749]], sorted(Counter(diffs).items()),
              'first divergence remaining', Counter(first), 'lock', Counter(locks))
        print(diffs)


if __name__ == '__main__':
    if sys.argv[1:] == ['run']:
        if batch(0, 4) >= 100:
            sys.exit('pilot exceeded budget')
        batch(4, 24)
    analyze()
