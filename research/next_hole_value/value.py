"""Conditional values after each possible first move, with exact reveal order."""
import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

base = Path(__file__).resolve().parent
out = base / "evidence"
panels = [*map(json.loads, (base.parent / "horizon_reversal/evidence/panels.jsonl").read_text().splitlines())]
graphs = [*map(json.loads, gzip.open(base.parent / "conditional_covers/evidence/graphs.jsonl.gz"))]
paths = {row['index']: row for row in map(json.loads, gzip.open(out / "paths.jsonl.gz"))}
census = [x for x in map(json.loads, gzip.open(base.parent / "common_budget/evidence/census.jsonl.gz"))
          if x[1] == 4]
pieces = 'IOTSZJL'


def save(name, lines):
    raw = ''.join(json.dumps(x, separators=(',', ':'))+'\n' for x in lines).encode()
    p = out / name
    if '--save' in sys.argv or '--'+name.split('.')[0] in sys.argv:
        with p.open('xb') as f:
            f.write(gzip.compress(raw, mtime=0))
    else:
        assert raw == gzip.open(p).read()


def bits(m):
    while m:
        e = m & -m
        yield e.bit_length()-1
        m -= e


def sizes(i):
    n = graphs[i]['sizes'][-1]
    return n, n-1 or 7


def describe(i, parent, u):
    row = panels[i]
    avail = [p for j, p in enumerate(pieces) if row["mask"] >> j & 1]
    g, t, d, held, bag, *a = graphs[i]["physical"][4][parent].split("/")
    word = ''
    width = 5040
    n, m = sizes(i)
    z = u*n*m
    for _ in range(5):
        width //= len(avail)
        k, z = divmod(z, width)
        word += avail.pop(k)
        if not avail:
            avail = list(pieces)
    assert len(avail) == n and z == 0
    return dict(a=list(map(int, a)), g=int(g), h=row['h'][int(d):], held=held, ready=row['q'][4:]+word,
                last=''.join(avail))


def holes(i):
    return [z for z in range(10) if z != int(panels[i]['h'][-1])]


def group_routes(i, child):
    # One entry for each (public prefix, X, second move, common route
    # until reveal). Each tuple stores a vector indexed by Y, with bits
    # for the compatible tenth holes. Also keep full old paths for delay.
    inputs = paths[i]
    n, m = sizes(i)
    archive = inputs["children"][str(child)]
    masks = [int(x, 16) for x in inputs['masks']]
    packets = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0]*m)))
    at_seven = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0]*m)))
    late = defaultdict(lambda: defaultdict(lambda: [0]*m))
    for path, old, r, tails in archive:
        if not tails:
            continue
        by_letter = defaultdict(lambda: [0]*m)
        for z, index, _ in tails:
            assert masks[index] & ~masks[old] == 0
            for word in bits(masks[index]):
                b, y = divmod(word, m)
                by_letter[b][y] |= 1 << z
        remaining = 7-int(graphs[i]['physical'][5][child].split('/')[2])
        assert remaining > 0
        prefix = []
        for key in path:
            prefix.append(key)
            remaining -= key.endswith('/-1')
            if not remaining:
                break
        for b, v in by_letter.items():
            q = at_seven[b][path[0]][tuple(prefix)]
            p = packets[b][path[0]][tuple(path[:max(1, r)])]
            for y, win in enumerate(v):
                q[y] |= win
                p[y] |= win
                late[b][path[0]][y] = max(late[b][path[0]][y], win.bit_count())
    return packets, late, at_seven


def price(i, child):
    n, m = sizes(i)
    g, _, d = map(int, graphs[i]['physical'][5][child].split('/')[:3])
    visible = g > 9-d
    packets, late, at_seven = group_routes(i, child)
    values = {}
    for b, actions in packets.items():
        best_known = [0]*10
        if_y, physical = [0]*m, [0]*m
        later = legal = seven = 0
        for action, groups in actions.items():
            no_reveal, union = [0]*m, [0]*m
            for v in groups.values():
                for y, win in enumerate(v):
                    no_reveal[y] = max(no_reveal[y], win.bit_count())
                    union[y] |= win
            for y in range(m):
                physical[y] |= union[y]
                if_y[y] = max(if_y[y], no_reveal[y])
            for z in holes(i):
                best_known[z] = max(best_known[z], sum((w >> z) & 1 for w in union))
            legal = max(legal, sum(no_reveal))
            delayed = at_seven[b][action].values()
            seven = max(seven, sum(max(w.bit_count() for w in column) for column in zip(*delayed)))
            later = max(later, sum(late[b][action]))
        known = sum(best_known)
        if visible:
            legal = known
            if_y = [x.bit_count() for x in physical]
        oracle = sum(x.bit_count() for x in physical)
        assert later <= seven <= legal <= known <= oracle
        assert legal <= sum(if_y) <= oracle
        # No information about the hole is suppressed before the first action
        # in this function. The caller handles visible and hidden parents.
        values[b] = [legal, later, known, sum(if_y), oracle, best_known, physical, seven]
    return values


def enumerate_cases():
    values = {}
    for i, t, parent, u, n, v, masks in census:
        assert n == sizes(i)[0]
        _, m = sizes(i)
        obs = describe(i, parent, u)
        hidden = obs['g'] == len(obs['h'])
        assert hidden or obs['g'] > len(obs['h'])
        menu = {}
        for k, short in enumerate(masks):
            if not short:
                continue
            child = graphs[i]['raw'][4][parent][k]
            if (i, child) not in values:
                values[i, child] = price(i, child)
            table = values[i, child]
            name = graphs[i]['labels'][4][parent][k]
            options = []
            for x in range(n):
                row = table.get(u*n+x)
                if row:
                    assert short >> x & 1
                options.append(row)
            menu[name] = (short, options)
        for z in [None] if hidden else holes(i):
            actions = {}
            for name, (short, options) in menu.items():
                active = [a for a in options if a]
                if hidden:
                    scores = [sum(a[j] for a in active) for j in [0,1,2,3,4,7]]
                else:
                    # This particular tenth hole is already visible.
                    observed = sum(a[5][z] for a in active)
                    full = sum((w >> z) & 1 for a in active for w in a[6])
                    scores = [observed, None, observed, full, full, None]
                assert scores[0] <= scores[4] <= short.bit_count()*m*(9 if hidden else 1)
                actions[name] = [short, *scores]
            assert max(r[0].bit_count() for r in actions.values()) == v[1] == v[0]
            yield [[i, parent, u, z], n, m, actions]


if __name__ == '__main__':
    data = list(enumerate_cases())
    save('values.jsonl.gz', [[r,n,m,{k:v[:-1] for k,v in a.items()}] for r,n,m,a in data])
    save('seven.jsonl.gz', [[r,[v[-1] for v in a.values()]] for r,n,m,a in data if r[-1] is None])
    print(len(census), len(data), sum(len(r[-1]) for r in data))
