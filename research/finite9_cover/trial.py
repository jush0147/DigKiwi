"""Paired full-game experiment. Run from the repository root with python3."""
import gzip
import json
import resource
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARMS = ('screen', 'first', 'all')


def source(i):
    return dict(seed=14317001001+i, stage=(0, 10, 40, 60)[i % 4])


def request(i, roll, j, arm):
    req = dict(source(i), roll=[t['inputs'] for t in roll], arm='screen',
               world=14327001001+2*i+j, finite_only=True)
    if arm != 'screen':
        req['cover'] = arm
    return req


def call(req):
    return json.loads(subprocess.check_output([
        'prlimit', '--cpu=25:25', '--', ROOT/'target/release/examples/full_cheese', '--projection'],
        input=json.dumps(req), text=True, cwd=ROOT, timeout=150))


def cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime+r.ru_stime


def validate(r, arms=ARMS):
    i = r['i']
    assert r['source'] == source(i)
    assert len(r['pairs']) == 2
    ref = r['pairs'][0]['screen']['entry']
    for pair in r['pairs']:
        if 'first' in arms:
            assert pair['first']['cover'][0] == pair['all']['cover'][0]
            assert pair['first']['finite'][0]['inputs'] == pair['all']['finite'][0]['inputs']
        if 'direct' in arms:
            for t, u, v, w in zip(pair['all']['finite'], pair['direct']['finite'],
                                  pair['all']['cover'], pair['direct']['cover']):
                assert t['before'] == u['before']
                assert v['known_finish'] == w['known_finish'] and not w['candidates']
                if v['candidates']:
                    assert v['candidates'][0][0] == w['chosen']
                if t['inputs'] != u['inputs']:
                    assert v['chosen'] != w['chosen']
                    break
        for arm in arms:
            game = pair[arm]
            assert game['entry'] == ref == game['finite'][0]['before']
            ts = game['finite']
            assert len(game.get('cover', [])) == dict(screen=0, first=1, all=len(ts), direct=len(ts))[arm]
            rem = 9
            for t in ts:
                b = t['before']
                assert len(b['current_and_next_five']) == 6 and b['garbage'] == rem
                assert not t['added'] and t['inputs'][-1] == 'HD'
                empty = b['hold'] is None and t['inputs'][0] == 'Hold'
                after = t['after_empty_hold']
                assert empty == bool(after)
                if after:
                    assert after['revealed'] == b['revealed']+1
                    assert after['current_and_next_five'][:5] == b['current_and_next_five'][1:]
                rem -= t['dug']
            assert rem == 0 and not game['continuation']
            # Each garbage row needs one cell. No garbage is added in finite play.
            initial = sum(c != '.' for row in ref['board_bottom_up'][9:] for c in row)
            assert initial+4*len(ts) == 9+10*sum(t['lines']-t['dug'] for t in ts)+ts[-1]['ordinary_cells_after']
    for arm in arms:
        assert r['pairs'][0][arm]['finite'][0]['inputs'] == r['pairs'][1][arm]['finite'][0]['inputs']
    assert r['pairs'][0]['all']['cover'][0] == r['pairs'][1]['all']['cover'][0]


def batch(lo):
    start = cpu()
    ids = range(lo, lo+4)
    with ThreadPoolExecutor(4) as pool:
        rolls = list(pool.map(call, map(source, ids)))
        reqs = [request(i, rolls[i-lo][0], j, a) for i in ids for j in range(2) for a in ARMS]
        games = iter(list(pool.map(call, reqs)))
    changed = 0
    with gzip.open(HERE/f'data/batch{lo}.jsonl.gz', 'wt') as f:
        for i, (roll, ticks) in zip(ids, rolls):
            pairs = [{a: next(games) for a in ARMS} for _ in range(2)]
            r = dict(i=i, source=source(i), roll=roll, roll_ticks=ticks, pairs=pairs)
            validate(r)
            changed += sum([t['inputs'] for t in p['all']['finite']] !=
                           [t['inputs'] for t in p['screen']['finite']] for p in pairs)
            print(json.dumps(r), file=f)
    secs = cpu()-start
    print(lo, 'CPU', secs, 'changed', changed, flush=True)
    return secs, changed


if __name__ == '__main__':
    total, changed = batch(0)
    if total >= 160 or not changed:
        raise SystemExit('pilot stop')
    for lo in (4, 8, 12):
        if total >= 1000:
            raise SystemExit('CPU stop')
        total += batch(lo)[0]
