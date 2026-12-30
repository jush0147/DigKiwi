"""Finite census and a policy replay stopping at the first fully informed prefix."""
import itertools
import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

WORDS = ["".join(w) for w in itertools.permutations("JOSZ", 3)]


def records(path):
    with lzma.open("../" + path + "/evidence/" + {
        "incremental_refill": "warm", "refill_composition": "data",
        "window_value": "menu"}[path] + ".xz") as f:
        yield from map(json.loads, f)


def read(path, n):
    out = {}
    for line in open("target/" + path):
        j, *data = line.split()
        assert len(data) == n * 24 and int(j) not in out
        it = iter(int(x, 16) for x in data)
        out[int(j)] = list(zip(*[it] * n, strict=True))
    return out


def compare(rows, goal, bounds, resolved):
    full = read("full", 6)
    hist = Counter()
    swap = Counter()
    wh = [j for j, row in enumerate(rows) if len(row[2]) == 6]
    assert len(wh) == 3263 and list(bounds) == list(full) == list(resolved) == wh
    for j in wh:
        s = rows[j][1].bit_length()-1
        valid = sum(1 << (t*10+q) for t in range(10) for q in range(10)
                    if s != t and t != q)
        for i, (a, b, c, d, e, f) in enumerate(bounds[j]):
            query = goal[j][i]
            lo, hi = a | c | e, b | d | f
            assert not ((a & ~b) | (c & ~d) | (e & ~f))
            assert not (lo & ~query or query & ~hi or hi & ~valid)
            assert resolved[j][i] == (query,)
            A, B, C, D, E, F = full[j][i]
            assert lo == A | C | E and hi == B | D | F
            hist.update(dict(total=81, masks=1, open_masks=int(hi != lo)))
            for name, bits in dict(
                reference=query, plain_drop=a, plain_static=b, lower=lo, upper=hi,
                unknown=hi ^ lo, rejected=valid ^ hi, inside_yes=query ^ lo,
                inside_no=hi ^ query, assist_required=query & ~b,
                before_required=query & ~(b | f), middle_required=query & ~(b | d),
                drop_not_direct=a & ~A, parking_first_needed=a & ~(A | E),
            ).items():
                hist[name] += bits.bit_count()
            u,v,w = WORDS[i]
            if u < v:
                ii = WORDS.index(v+u+w)
                assert bounds[j][ii][:2] == (a,b)
                other = goal[j][ii]
                diff = query ^ other
                assert not diff & a
                swap.update(dict(
                    cases=81, both=(query & other).bit_count(),
                    either=diff.bit_count(), outside_plain=(diff & ~b).bit_count(),
                    inside_plain=(diff & b).bit_count()))
    print("all six-lock histories", dict(hist))
    print("UV swap", dict(swap))


def observed(u, stq, p):
    k = len(p)
    d = sum(step[1] for step in p)
    shown = 0 if not p else max(0, min(3, d + p[-1][3] - 4))
    return (str(p), u[:k], stq[:shown])


def cutoff(p):
    d = 0
    for k, (_, dig, _, g, _) in enumerate(p, 1):
        d += dig
        if k >= 3 and d+g >= 8:
            return k
    raise ValueError


def old_policy(rows):
    # Compile the legacy choices only to the cut. No success oracle at query time.
    table = {}
    legacy = {}
    with lzma.open("../incremental_refill/evidence/keys.xz") as f:
        for item in map(json.loads, f):
            mode, u, stq, _, a = item["tag"].split(".")
            if mode != "best":
                continue
            p = rows[int(a)][2]
            for k in range(cutoff(p)):
                key = observed(u, stq, p[:k])
                assert table.setdefault(key, p[k]) == p[k]
            legacy[1000*WORDS.index(u)+int(stq)] = int(a)
    assert len(legacy) == 7256
    return table, legacy


def run(table, u, stq):
    path = []
    d = 0
    while len(path) < 6:
        step = table.get(observed(u, stq, path))
        if step is None:
            return False, path
        path.append(step)
        d += step[1]
        if len(path) >= 3 and d+step[3] >= 8:
            return True, path
    raise ValueError


def requests(rows):
    table, legacy = old_policy(rows)
    cells = defaultdict(set)
    for j, (_, code, p, _) in enumerate(rows):
        cells[str(p[:cutoff(p)]), code.bit_length()-1].add(j)
    domains = Counter()
    all_jobs = {}
    with open("target/queries","w") as out:
        for i, u in enumerate(WORDS):
            for s,t,q in itertools.product(range(10),repeat=3):
                if s == 2 or s == t or t == q:
                    continue
                token = f"{s}{t}{q}"
                w = i*1000+int(token)
                ok, path = run(table, u, token)
                domains[ok,len(path),path[-1][3]] += 1
                cand = cells[str(path),s] if ok else set()
                all_jobs[w] = cand
                for j in sorted(cand):
                    p = rows[j][2]
                    if len(p)==6:
                        print(json.dumps([*p[-1][2:],u,s,t,q],separators=(",",":")),file=out)
                    else:
                        assert p==path and len(p)==5
    print("legacy decisions",len(table),"cuts",sorted(domains.items()))
    assert len(all_jobs)==17496
    return legacy, all_jobs


def assess(rows, goal, bounds, legacy, jobs):
    core = {int(line.split()[0]) for line in open("../window_value/evidence/compulsory")}
    assert len(core)==77
    choices = {}
    for w, a, k, z, endpoints in records("window_value"):
        assert a == legacy[w] and k == cutoff(rows[a][2])
        choices[w] = {j for j,*_ in endpoints}
    assert choices.keys() == legacy.keys()
    pool = set.union(*choices.values())
    assert len(pool)==91
    # The first two extra routes are from #372's loss objective (not #361 ties).
    study = {"extra77":pool-core, "extra79":pool-core-{2770,2442},
             "outside91":set(range(len(rows)))-pool, "all":set(range(len(rows)))}
    counts = defaultdict(Counter)
    fails = defaultdict(list)
    found = set()
    single = iter(open("target/answers"))
    with open("target/census","w") as ledger:
        for w, cand in jobs.items():
            i, tq = w//1000,w%100
            lo, hi, yes, skipped = set(),set(),set(),set()
            for j in sorted(cand):
                ok = goal[j][i] >> tq & 1
                if ok:
                    yes.add(j)
                if len(rows[j][2])==5:
                    skipped.add(j)
                    continue
                a,b,c,d,e,f = bounds[j][i]
                l = (a|c|e)>>tq & 1
                u = (b|d|f)>>tq & 1
                if l:
                    lo.add(j)
                if u:
                    hi.add(j)
                assert list(map(int,next(single).split()))==[l,u,ok]
            assert yes==choices.get(w,set()) and skipped<=yes
            assert not skipped or skipped==cand
            assert lo<=yes-skipped<=hi<=cand
            found.update((w,j) for j in yes-core)
            print(json.dumps([w,*map(sorted,(cand,skipped,lo,hi,yes))],
                             separators=(",",":")),file=ledger)
            for key, batch in study.items():
                jj = (cand-skipped) & batch
                l, u, v = jj & lo, jj & hi, jj & yes
                counts[key].update(dict(
                    candidates=len(jj),lower=len(l),upper=len(u),positive=len(v),
                    cut=int(bool(jj)),sure=int(bool(l)),trigger=int(bool(u)),
                    needed=int(bool(v)),unknown=int(bool(u-l)),
                    successful_unknown=int(bool(v-l)),false_alarm=int(bool(u) and not v)))
                if u-v:
                    fails[key].append((w,sorted(u-v)))
    assert next(single,None) is None
    for key in study:
        print(key,dict(counts[key]))
        if key.startswith("extra"):
            print("false positives",fails[key])
    assert len(found)==311
    return found


def examples(rows, goal, bounds, found):
    # One previously archived physical witness for every positive extra query.
    examples = {}
    with lzma.open("../window_value/evidence/keys.xz") as f:
        for j,w,t,n,g,h,b,keys in map(json.loads,f):
            if (w,j) in found:
                examples.setdefault((w,j),(t,n,keys))
    assert set(examples)==found
    with open("target/inputs","w") as out:
        for (w,j),(t,n,keys) in sorted(examples.items()):
            i,tq = w//1000,w%100
            u,v,z = WORDS[i]
            other = WORDS.index(v+u+z)
            seq = "SJILTI"+WORDS[i]+next(c for c in "JOSZ" if c not in WORDS[i])
            holes = "4872"+str(w%1000).zfill(3)
            while len(holes)<100:
                holes+=str((int(holes[-1])+1)%10)
            tag = f"{w}.{j}.{t}.{n}"
            item = dict(tag=tag,keys=keys,pieces=seq+"IJLOSTZ"*2,garbage=holes,
                        start=[[513]+[0]*8,3,0,"L"])
            print(json.dumps(item,separators=(",",":")),file=out)
            a,b,c,d,e,f = bounds[j][i]
            if not (goal[j][other]>>tq&1) and not (b>>tq&1):
                print("order + assist",tag,WORDS[i],keys)


if __name__=="__main__":
    rows = list(records("refill_composition"))
    legacy, jobs = requests(rows)
    if "prepare" in sys.argv:
        sys.exit()
    old = list(records("incremental_refill"))
    goal = []
    for j, ((a,e,s,m),r) in enumerate(zip(old,rows,strict=True)):
        assert (j,r[0],r[1])==(a,e,s)
        goal.append([int(x,16)|int(y,16)|int(z,16) for x,y,z in m])
    gate = read("gate",6)
    compare(rows, goal, gate, read("exact",1))
    found = assess(rows,goal,gate,legacy,jobs)
    examples(rows,goal,gate,found)
