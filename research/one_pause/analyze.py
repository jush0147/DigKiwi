"""Aggregate complete paired denominators. No inference over initial seeds."""
import json
from collections import Counter, defaultdict
from itertools import combinations


def load(name):
    return map(json.loads, open("target/"+name))


def indexed(name):
    data = {}
    for g, k, *rest in load(name):
        assert (g,k) not in data
        data[g,k] = rest
    return data


states = indexed("states")
depths = indexed("d2")
cert = indexed("cert")
paths = indexed("paths")
assert len(states) == 2212 and states.keys() == depths.keys() == cert.keys()
assert len(paths) == 282
print("Post Z")
print("D  projected direct/static, actual direct/static, forced-D legal, legal, certificate, necessary help, clear tests")
for d in range(1,6):
    counts = Counter()
    trials = [0]*4
    for key, (q,) in depths.items():
        hit, stats = cert[key]
        tests = stats[d-1]
        trials = [a+b for a,b in zip(trials,tests)]
        assert hit <= min(q[0], q[2])
        counts.update(i for i,n in enumerate(q) if n >= d)
        counts[6] += hit >= d
        counts[7] += q[5] >= d > q[1]
        if q[0] >= d > hit:
            print("outside certificate", d, key, q)
    print(d, *[counts[i] for i in range(8)], trials)

print("Pre Z")
disp = defaultdict(Counter)
roots = Counter()
work = Counter()
cost = Counter()
seq = []
successful = defaultdict(set)
with open("target/profiles","w") as out:
    for game,k,g,new,groups in load("packed"):
        key = game,k
        seq.append(key)
        roots[g] += 1
        _, (pre,w,h), (post,actual,hs) = states[key]
        assert h[:5] == new[:g] and hs[:5] == new and g == len(h)
        masks = Counter()
        hist = None
        catalog = {}
        for p,saved,boards,idx,data,work1 in groups:
            work.update(work1)
            if g < 5:
                cost.update(work1)
            start = len(catalog)
            if idx is not None:
                assert hist is None
                hist = 1 << (start+idx)
                assert boards[idx] == post and saved == actual[0]
            for i,b in enumerate(boards):
                catalog[p,saved,tuple(b)] = 1 << (start+i)
            assert len(catalog) == start+len(boards)
            for u, m in data:
                masks[u] |= int(m,16) << start
        assert hist and len(masks) == min(5,g)+sum(9**j for j in range(1,6-g))
        work["candidates"] += len(catalog)
        prefix = "".join(map(str,new))
        for d in range(1,6):
            assert bool(masks[prefix[:d]] & hist) == (depths[key][0][4] >= d)
            work[f"actual{d}"] += bool(masks[prefix[:d]])
            work[f"historical{d}"] += bool(masks[prefix[:d]] & hist)
            work[f"any{d}"] += any(len(u)==d and m for u,m in masks.items())
        if g >= 5:
            continue
        for d in range(g+1,6):
            subsets = [defaultdict(set) for _ in range(g+2)]
            observed = Counter()
            for u, moves in paths[key][0]:
                if len(u) != d:
                    continue
                p,s,b,_ = moves[0]
                observed[u] |= catalog[p,s,tuple(b)]
                for n, bucket in enumerate(subsets):
                    actions = tuple((p,s,tuple(b)) for p,s,b,_ in moves[:n])
                    bucket[actions].add(u)
            valid = {u:m for u,m in masks.items() if len(u)==d and m}
            assert dict(observed) == valid
            best = [max(map(len,bucket.values()),default=0) for bucket in subsets]
            assert best == sorted(best,reverse=True)
            hist_hits = sum(bool(hist & m) for m in valid.values())
            assert hist_hits <= best[1]
            # Minimum list of root actions whose union attains the offline upper bound.
            universe = set(valid)
            vals = list(subsets[1].values())
            need = next(n for n in range(len(vals)+1)
                        if any(set().union(*c) == universe for c in combinations(vals,n)))
            assert (need >= 2) == (best[0] > best[1])
            if need >= 2 or best[-1] < best[1]:
                print("split", key, g, d, best, "Z menu", need)
            total = disp[g,d]
            total.update({"cases":1, "old":int(masks[prefix[:g]]!=0),
                          "active":int(bool(valid)), "hist":hist_hits,
                          "Z_loss":int(need>=2), "D_loss":int(best[-1]<best[1]),
                          "menu"+str(need):1})
            total.update({f"at{i}":v for i,v in enumerate(best)})
            if best[0]:
                successful[g,d].add(game)
            print(json.dumps([game,k,g,d,best,need,hist_hits],separators=(",",":")),file=out)
assert seq == [key for key, (_,pre,_) in states.items() if pre[1][0] != "-"]
print("Roots", sorted(roots.items()))
print("Work", sorted(work.items()))
print("Crossing work", sorted(cost.items()))
for key in sorted(disp):
    print(key, "games with hits",len(successful[key]), sorted(disp[key].items()))
print("paths", sum(len(l) for l, in paths.values()))

# #385 used 4 as the sentinel for two digs requiring more than three locks.
import lzma
with lzma.open("../refill_gate/audit/back.xz", "rt") as ref:
    for old, (key, (q,)) in zip(ref, depths.items(), strict=True):
        game, k, g, _, drop, rest, air, free, static, pv, ps = map(int, old.split())
        assert (game,k) == key and len(states[key][1][2]) == g
        assert (pv, ps) == (q[0] >= 2, q[1] >= 2)
        assert free == (2 if q[4] >= 2 else 3 if q[5] >= 2 else 4)
print("All two-dig projected bits and unrestricted objectives agree with #385.")
