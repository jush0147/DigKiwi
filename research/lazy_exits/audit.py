"""Independent tests against the previous solver's complete relation, only after solving."""
import collections
import json
import lzma
from functools import lru_cache

from solve import read
from menus import extract, precompute, front, union, evaluate, enough
from confirm import confirm


def refs():
    for name in ['input', 'v']:
        with lzma.open('../exit_choice/evidence/' + name + '.result.xz') as f:
            yield from map(json.loads, f)


def key(x):
    n, d, b, h = x
    return n, d, tuple(b), h


def decode(t, graph):
    ids = {key(s): int(i) for i, s in t[1].items()}
    return {j: ids[key(s)] for j, (s, _) in enumerate(graph) if key(s) in ids}


def reconstruct(x, t, data):
    # Test only. Materialize (a,b,e) masks from the graph, then compare all triples.
    _, _, _, rows = data
    if not rows:
        return {}
    labels = decode(t, rows)
    current = {(0, ()): (1 << len(x['words'])) - 1}
    final = collections.defaultdict(int)
    while current:
        child = collections.defaultdict(int)
        for (i, link), mask in current.items():
            (n,d,*_), edges = rows[i]
            for j, m, _ in edges:
                if not m & mask:
                    continue
                k, digs, *_ = rows[j][0]
                assert k == n + 1 and 0 <= digs - d <= 1
                record = list(link)
                if k <= 2:
                    record.append(labels[j])
                if d < x['cross'] == digs:
                    record.append(labels[j])
                if digs == x['left']:
                    a, b, e = record
                    if x['cross'] == 1 and t[1][str(a)][1] == 1:
                        b, e = e, b
                    final[a,b,e] |= m & mask
                else:
                    child[j,tuple(record)] |= m & mask
        current = child
    return dict(final)


def possible(sets, bound):
    # Branch on the smallest remaining row. Equal residual problems are counted once.
    ordered = sorted(map(frozenset, sets), key=len)
    @lru_cache(None)
    def visit(rest, k):
        if not rest:
            return True
        if not k:
            return False
        residual = {tuple(i for i in rest if e not in ordered[i]) for e in ordered[rest[0]]}
        return any(visit(s,k-1) for s in residual)
    return visit(tuple(range(len(ordered))),bound)


def proof(labels, F, B, goals, certificate):
    keep, cuts = certificate
    assert enough(F, B, goals, {labels[e] for e in keep})
    if not cuts:
        assert len(keep) == 1
        return
    clauses = []
    for goal, fail, reply in cuts:
        assert goal in goals
        test = {(labels[a],labels[b]): v for a,b,v in fail}
        # Each possible first action needs one whole failed q group. Test even
        # a,b discarded by the solver, using the old table.
        clause = set()
        used = set()
        for a, bs in F.items():
            viable = {}
            for mask in B.values():
                need = mask & goal
                if need:
                    viable[need] = [b for b, es in bs.items() if union(es.values()) & need == need]
            if not all(viable.values()):
                continue
            q = next(need for need, group in viable.items()
                     if all(test.get((a,b),0) & need for b in group))
            for b in viable[q]:
                v = test[a,b]
                assert v.bit_count() == 1
                used.add((a,b))
                clause.update(e for e,m in bs[b].items() if v&m)
        assert used == set(test)
        assert clause == {labels[e] for e in reply}
        assert set(keep).intersection(reply)
        clauses.append(clause)
    assert not possible(clauses, len(keep)-1)


def check(x,t,data,s,totals):
    B,d,_ = extract(x,t)
    F,O = precompute(d)
    assert data[1] == union(O.values())
    if not d:
        assert s is None
        totals.update(zero=1)
        return
    goals, values, n, joint, options, chosen, _, _ = s
    assert goals == front(F,B)
    fixed = max(union(es.values()).bit_count() for bs in F.values() for es in bs.values())
    adv = max(union(union(es.values()) for es in bs.values()).bit_count() for bs in F.values())
    assert values == [fixed,evaluate(F,B),adv,data[1].bit_count()]
    labels = decode(t,data[3])
    proof(labels,F,B,goals,joint)
    if len(goals) > 1:
        assert set(map(int,options)) == {v for v in goals if v.bit_count()==values[1]}
        for z, sol in options.items():
            proof(labels,F,B,[int(z)],sol)
        assert len(options[str(chosen)][0])==min(len(r[0]) for r in options.values())
    totals.update(positive=1, families=len(goals), joint_conditions=len(joint[1]))
    if data[0] == 'circuit':
        assert reconstruct(x,t,data) == d
    return d


def run():
    stats = [collections.Counter(), collections.Counter()]
    menus = map(json.loads, lzma.open('../exit_choice/evidence/menus.xz'))
    for i,(x,t,g,s,full) in enumerate(zip(read('all'),refs(),read('lazy'),read('solutions'),
                                         read('full'),strict=True)):
        d = check(x,t,g,s,stats[int(i>=196)])
        assert reconstruct(x,t,full) == (d or {})
        if i < 196:
            hist = next(menus)[0]
            if hist:
                assert hist[1] == s[0] and len(hist[4]) == len(s[3][0])
                assert len(hist[3]) == len((s[4].get(str(s[5]),s[3]))[0])
            else:
                assert s is None
    print('H,V',*[dict(t) for t in stats],flush=True)
    examples = {x['probe_id']:(x,t) for x,t in zip(read('picks'),read('pexact'),strict=True)}
    verified = collections.Counter()
    for i,(g,s) in enumerate(zip(read('pgraph'),read('psolutions'),strict=True)):
        if i not in examples:
            continue
        x,t = examples[i]
        check(x,t,g,s,verified)
        print('P',i,s[1],confirm(x,t),flush=True)
    print('exceptions',dict(verified))


if __name__=='__main__':
    run()
