"""Cross one visible hole with BC-4's internal search seed. No environment RNG."""
import gzip
import json
import resource
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEPTHS = (1, 3, 5, 7, 9)


def sources():
    for n in range(0, 24, 4):
        with gzip.open(HERE.parent / f'paired_refill/data/batch{n}.jsonl.gz') as f:
            for line in f:
                g = json.loads(line)
                arm = g['arms'][0]
                yield g['i'], g['stage'], arm['entry'], arm['finite'][0]['inputs']


def move_hole(obs, depth):
    rows = list(obs['board_bottom_up'])
    assert obs['garbage'] == 9 and all(r.replace('.', '') == 'G'*9 for r in rows[:9])
    idx = 9 - depth
    old = rows[idx].index('.')
    forbidden = {rows[j].index('.') for j in range(max(0, idx-1), min(9, idx+2))}
    new = max((c for c in range(10) if c not in forbidden), key=lambda c: abs(c-old))
    rows[idx] = 'G'*new + '.' + 'G'*(9-new)
    return dict(obs, board_bottom_up=rows)


def call(probes):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'obs.json'
        path.write_text(json.dumps(probes))
        lines = subprocess.check_output([
            'prlimit', '--cpu=12:12', '--', ROOT/'target/release/examples/full_cheese',
            '--probe', 'audit9', path], cwd=ROOT, text=True, timeout=90).splitlines()
    out = [json.loads(s) for s in lines]
    assert [v['id'] for v in out] == [v['id'] for v in probes]
    return {v.pop('id'): v for v in out}


def run(source):
    i, stage, obs, inputs = source
    edits = {d: move_hole(obs, d) for d in DEPTHS}
    def probe(label, board, seed=None):
        return dict(id=label, before=board, remaining=9, search_seed=seed)
    base = call([probe('aa', obs)] + [probe(f'bb{d}', edits[d]) for d in DEPTHS])
    assert base['aa']['inputs'] == inputs, i
    crossed = call([p for d in DEPTHS for p in (
        probe(f'ba{d}', edits[d], base['aa']['seed']),
        probe(f'ab{d}', obs, base[f'bb{d}']['seed']))])
    r = dict(i=i, stage=stage, entry=obs, runs={**base, **crossed})
    validate(r, source)
    return r


def validate(r, source):
    i, stage, obs, inputs = source
    runs = r['runs']
    assert (r['i'], r['stage'], r['entry'], runs['aa']['inputs']) == (i, stage, obs, inputs)
    assert len(runs) == 1 + 3*len(DEPTHS)
    for d in DEPTHS:
        a, b, c, e = cells(runs, d)
        assert a['seed'] != e['seed']
        for x, y in [(a, b), (e, c)]:
            assert x['seed'] == y['seed'] and x['queues'] == y['queues'], (i, d)
            assert len(x['queues']) == 4 and x['scores'] and y['scores']
        for x, y in [(a, c), (b, e)]:
            assert x['main'] == y['main'], (i, d)


def cells(runs, d):
    return [runs[k] for k in ('aa', f'ba{d}', f'ab{d}', f'bb{d}')]


def cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def batch(lo, hi):
    start = cpu()
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(run, list(sources())[lo:hi]))
    assert [r['i'] for r in rows] == list(range(lo, hi))
    secs = cpu()-start
    print(lo, hi, 'CPU', secs, flush=True)
    dest = HERE / f'data/batch{lo}.jsonl.gz'
    dest.write_bytes(gzip.compress(''.join(json.dumps(r)+'\n' for r in rows).encode(), mtime=0))
    return secs


def action(v):
    a = v['action']
    return a['piece'], a['use_hold'], sorted(a['cells'])


def costs(v):
    return {tuple(p): t for p, _, t in v['scores']}


def relative(v):
    def trunc(n, d):
        return n // d if n >= 0 else -((-n) // d)
    scores = {p: trunc(3*trunc(sum(t), 4) + max(t), 4) for p, t in costs(v).items()}
    best = min(scores.values())
    return {k: s-best for k, s in scores.items()}


def analyze():
    cases = list(sources())
    records = []
    for lo in [0, 4]:
        with gzip.open(HERE/f'data/batch{lo}.jsonl.gz') as f:
            records.extend(json.loads(line) for line in f)
    assert len(records) == len(cases) == 24
    for r, source in zip(records, cases):
        validate(r, source)
    for d in DEPTHS:
        changes = []
        for r in records:
            a, b, c, e = cells(r['runs'], d)
            x, y, z, w = map(action, (a, b, c, e))
            changes.append(dict(natural=x!=w, hole_a=x!=y, hole_b=z!=w, seed_A=x!=z,
                                seed_B=y!=w, queues=a['queues']!=c['queues'],
                                main=a['main']!=b['main'], scores=a['scores']!=b['scores'],
                                root_set=costs(a).keys()!=costs(b).keys(),
                                costs=costs(a)!=costs(b), relative=relative(a)!=relative(b),
                                seed_only=x!=w and x==y and z==w,
                                hole_only=x!=w and x==z and y==w))
        print(d, {k: sum(v[k] for v in changes) for k in changes[0]})


if __name__ == '__main__':
    if sys.argv[1:] == ['run']:
        if batch(0, 4) >= 90:
            sys.exit('pilot exceeded budget')
        batch(4, 24)
    analyze()
