"""Construct joint short/long witnesses for selected conditional decisions."""
from collections import defaultdict
import gzip
import json
from value import graphs, paths, holes, out, pieces, save


def prefix(i, p):
    g = graphs[i]
    steps = []
    for t in reversed(range(4)):
        p, k = next((j, a) for j, children in enumerate(g['raw'][t])
                    for a, child in enumerate(children) if child == p)
        steps.append(g['labels'][t][p][k])
    assert p == 0
    return steps[::-1]


def choose(seq):
    return max(seq, key=lambda item: sum(w[-1] == 10 for w in item))


def policy(job, key, mode, force=None):
    i, p, u, z = job['ref']
    obs = job['obs']
    k = graphs[i]['labels'][4][p].index(key)
    child = graphs[i]['raw'][4][p][k]
    g, _, d = map(int, graphs[i]['physical'][5][child].split('/')[:3])
    n = len(obs['last'])
    m = n-1 or 7
    rs = [z] if z is not None else holes(i)
    visible = mode == 'normal' and g > 9-d
    archive = paths[i]
    masks = [int(v, 16) for v in archive['masks']]
    short = job['menu'][key][0]
    plans = []
    for j, x in enumerate(obs['last']):
        start = (u*n+j)*m
        ys = obs['last'].replace(x, '') or pieces
        options = defaultdict(lambda: defaultdict(list))
        for route, old, r, extensions in archive['children'][str(child)]:
            if force and route[0] != force:
                continue
            if not masks[old] >> start & 1:
                continue
            assert masks[old] >> start & ((1 << m)-1) == (1 << m)-1
            if mode == 'late':
                r = len(route)
            if mode == 'seven':
                r = [b+1 for b, t in enumerate(route) if t.endswith('/-1')][6-d]
            options[route[0]][tuple(route[:max(1, r)])].append((route, extensions))
        if not options:
            assert not short >> j & 1
            plans.extend([x, y, h, [key], 0] for h in rs for y in ys)
            continue
        assert short >> j & 1
        for known in ([[h] for h in rs] if visible else [rs]):
            def shared(group, l, y):
                works = {}
                for route, exts in group:
                    for h, idx, suffix in exts:
                        if masks[idx] >> (start+l) & 1:
                            works.setdefault(h, route+suffix)
                return [[x, y, h, [key]+works.get(h, group[0][0]), 10 if h in works else 9]
                        for h in known]

            def second(groups):
                return [w for l, y in enumerate(ys)
                        for w in choose(shared(v, l, y) for v in groups.values())]

            plans.extend(choose(second(a) for a in options.values()))
    assert len(set(tuple(row[:3]) for row in plans)) == n*m*len(rs) == len(plans)
    assert sum(row[-1] >= 9 for row in plans) == short.bit_count()*m*len(rs)
    v = job['menu'][key]
    goal = (job['seven'][list(job['menu']).index(key)] if mode == 'seven'
            else v[1 if mode == 'normal' else 2])
    assert sum(row[-1] == 10 for row in plans) == goal
    return dict(first=key, mode=mode, plans=plans)


def build(job):
    i, p, u, z = job['ref']
    witnesses = [policy(job, key, mode) for key in job['menu']
                 for mode in (['normal'] if z is not None else ['normal', 'seven', 'late'])]
    return dict(ref=job['ref'], obs=job['obs'], prefix=prefix(i, p), witnesses=witnesses)


cases = [[13, 20, 821, None], [70, 240, 1008, None], [13, 0, 343, None], [10, 1149, 20, 1]]
jobs = list(map(json.loads, gzip.open(out/'queries.jsonl.gz')))
results = [build(next(j for j in jobs if j['ref'] == ref)) for ref in cases]
save('policies.jsonl.gz', results)
print(sum(len(w['plans']) for r in results for w in r['witnesses']), 'conditional entries')

job = next(j for j in jobs if j['ref'] == cases[0])
a, b = '1/0/5/0', '5/1/7/-1'
order = [policy(job, k, 'normal', other) for k, other in [(a,b),(b,a)]]
save('orders.jsonl.gz', [dict(ref=job['ref'], obs=job['obs'], prefix=prefix(13,20), witnesses=order)])
