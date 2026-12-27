"""Run every returned policy witness from the start of its 100-line game."""
from solve import read
from source import inputs, prefix, run, dump
from replay import pad
from collections import Counter


def audit(x, g, rows, goal, plan, keep, export, totals):
    name, j, s = x["id"]
    a = prefix(name, j, g, s, "start")
    assert a["pieces"][s+1] == x["tape"][0]
    assert a["garbage"][100-x["left"]:98] == x["holes"][:-2]
    assert sum(1 << x['words'].index(w) for w in plan) == goal
    items = []
    commands = {}
    for w, (link, path) in plan.items():
        assert len(path) <= x['left'] + 2 and link[2] in keep
        for n, key in enumerate(path):
            public = w[:n], tuple(path[:n])
            assert commands.setdefault(public, key) == key
        seq, garbage = pad(a['pieces'][:s+1]+x['tape']+w, a['garbage'][:-2]+x['holes'][-2:])
        items.append(dict(tag=w, pieces=seq, garbage=garbage, keys=a['keys']+path))
    runs = run(items)
    if export:
        dump(export, [goal, items])
    for w, trace in runs.items():
        assert trace[s][:6] == [100-x['left'], x['left'], x['b']+[0]*6, x['hold'],
                               x['tape'][0], list(x['tape'][1:])]
        assert trace[-1][:2] == [100, 0]
        link, path = plan[w]
        for id in link:
            n, d, b, hold = rows[id][0]
            assert trace[s+n][:4] == [100-x["left"]+d, x["left"]-d, b, hold]
        n, d, *_ = rows[link[2]][0]
        assert d == x['cross'] and trace[s+n-1][8] == 1
        totals.update(witnesses=1, prefix=s, tail=len(path))
    totals.update(policies=1)


def check():
    roots = list(inputs())
    with open('target/example', 'w') as export:
        for paths in [('all', 'lazy', 'solutions'), ('probe', 'pgraph', 'psolutions')]:
            stats = [Counter(), Counter()]
            for i, (x, data, result) in enumerate(zip(*map(read,paths), strict=True)):
                if result is None:
                    continue
                z,g = roots[x.get('root', i)]
                assert (z['id'], z['b'], z['hold']) == (x['id'], x['b'], x['hold'])
                goals, values, _, joint, options, chosen, plans, extra = result
                totals = stats[int(paths[0]=='all' and i>=196)]
                totals.update(roots=1)
                for target in goals:
                    example = export if paths[0]=='probe' and i==323 else None
                    audit(x, g, data[3], target, plans[str(target)], joint[0], example, totals)
                if extra:
                    audit(x, g, data[3], chosen, extra, options[str(chosen)][0], None, totals)
            print(paths[0], [dict(t) for t in stats if t], flush=True)


if __name__ == '__main__':
    check()
