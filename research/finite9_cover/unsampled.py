"""Remove only the world reranking pass. Keep discovery and new sources separate."""
import gzip
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from statistics import mean
from collections import Counter

from trial import HERE, validate, call, cpu, source, request
from analyze import read, compare, metrics

ARMS = ('screen', 'all', 'direct')


def run():
    start = cpu()
    with ThreadPoolExecutor(4) as pool:
        old = read()
        with gzip.open(HERE/'data/direct_old.jsonl.gz', 'wt') as f:
            for r in old:
                reqs = [request(r['i'],r['roll'],j,'direct') for j in range(2)]
                direct = list(pool.map(call, reqs))
                for pair, g in zip(r['pairs'],direct):
                    pair['direct'] = g
                validate(r, ARMS)
                print(json.dumps(direct),file=f)
        print('old CPU',cpu()-start,flush=True)
        for lo in range(16,32,4):
            if cpu()-start >= 450:
                raise SystemExit('CPU stop')
            ids = range(lo,lo+4)
            rolls = list(pool.map(call, map(source,ids)))
            reqs = [request(i,rolls[i-lo][0],j,arm) for i in ids for j in range(2) for arm in ARMS]
            games = iter(list(pool.map(call,reqs)))
            with gzip.open(HERE/f'data/batch{lo}.jsonl.gz','wt') as f:
                for i,(roll,ticks) in zip(ids,rolls):
                    pairs = [{a:next(games) for a in ARMS} for _ in range(2)]
                    r = dict(i=i,source=source(i),roll=roll,roll_ticks=ticks,pairs=pairs)
                    validate(r, ARMS)
                    print(json.dumps(r),file=f)
            print(lo,'cumulative CPU',cpu()-start,flush=True)


def summarize(rows):
    pairs = [p for r in rows for p in r['pairs']]
    assert len(rows)==16
    for r in rows:
        validate(r,ARMS)
    results = {}
    for a,b in [('direct','all'), ('direct','screen'), ('all','screen')]:
        results[a+'-'+b] = compare(rows,a,b)
        for k in ('both_win','both_lose'):
            results[a+'-'+b][k] = [rows[i]['i'] for i in results[a+'-'+b][k]]
    for arm in ARMS:
        games = [p[arm] for p in pairs]
        ms = [metrics(g) for g in games]
        avg = {k:mean(m[k] for m in ms) for k in ms[0]}
        results[arm] = dict(mean=avg,peak_kib=max(g['rss'] for g in games),
            ms_lock=1000*avg['cpu']/avg['locks'], low=sum(m['low'] for m in ms),
            distribution=Counter(m['locks'] for m in ms),lengths=[m['locks'] for m in ms])
    results['changed_openings'] = [r['i'] for r in rows if
        r['pairs'][0]['all']['finite'][0]['inputs']!=r['pairs'][0]['direct']['finite'][0]['inputs']]
    results['changed_games'] = sum([t['inputs'] for t in p['all']['finite']] !=
                                   [t['inputs'] for t in p['direct']['finite']] for p in pairs)
    return results


def assess():
    old = read()
    with gzip.open(HERE/'data/direct_old.jsonl.gz') as f:
        for r,line in zip(old,f,strict=True):
            for p,d in zip(r['pairs'], json.loads(line), strict=True):
                p['direct'] = d
    new = []
    for lo in range(16,32,4):
        with gzip.open(HERE/f'data/batch{lo}.jsonl.gz') as f:
            new.extend(json.loads(line) for line in f)
    assert [r['i'] for r in new]==list(range(16,32))
    print(json.dumps(dict(old=summarize(old),new=summarize(new)),indent=2))


if __name__ == '__main__':
    if sys.argv[1:]==['run']:
        run()
    else:
        assess()
