"""Census over all saved parents, then sample a reproducible development panel."""
import gzip
import json
import math
import random
import sys
from collections import Counter
from functools import reduce
from operator import or_
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "evidence"
PIECES = "IOTSZJL"
inputs = list(map(json.loads, (ROOT.parent / "horizon_reversal/evidence/panels.jsonl").read_text().splitlines()))
graphs = list(map(json.loads, gzip.open(ROOT.parent / "conditional_covers/evidence/graphs.jsonl.gz")))
later = list(map(json.loads, gzip.open(OUT / "late.jsonl.gz")))


def write(name, rows):
    data = "".join(json.dumps(x, separators=(",", ":")) + "\n" for x in rows)
    p = OUT / name
    if "--save" in sys.argv:
        if name.endswith(".gz"):
            with p.open("xb") as f:
                f.write(gzip.compress(data.encode(), mtime=0))
        else:
            with p.open("x") as f:
                f.write(data)
    else:
        assert data == (gzip.open(p).read().decode() if name.endswith(".gz") else p.read_text())


def maximal(seq):
    masks = set(seq) - {0}
    return tuple(sorted(m for m in masks if not any(n != m and m & n == m for n in masks)))


def decode(i, t, ordinal):
    r = inputs[i]
    sizes = graphs[i]["sizes"]
    letters = [p for j, p in enumerate(PIECES) if r["mask"] >> j & 1]
    prefix = ""
    for j in range(t+1):
        p, ordinal = divmod(ordinal, math.prod(sizes[j+1:t+1]))
        prefix += letters.pop(p)
        if not letters:
            letters = list(PIECES)
    return prefix, "".join(letters)


def task(i, t, j, u, arms, values, kind):
    r = inputs[i]
    word, last = decode(i, t, u)
    g, step, d, held, bag, *cap = graphs[i]["physical"][t][j].split("/")
    assert int(step) == t and int(bag) == r["mask"]
    h = r["h"][int(d):t+5]
    ready = r["q"][t:] + word
    assert 5 <= len(h) <= 7 and len(ready) == 6
    def letters(m):
        return "".join(p for k, p in enumerate(last) if m >> k & 1)
    winners = {graphs[i]["labels"][t][j][k]: letters(m) for k, m in enumerate(arms) if m}
    obs = dict(a=list(map(int, cap)), g=int(g), h=h, held=held, ready=ready, last=last)
    return dict(ref=[i, t, j, u], kind=kind, obs=obs, arms=winners, values=values)


def evaluate(index, t):
    # t is the number of moves played, t+5 the target. On the next
    # reveal we may use the complete order that can affect the target.
    g, k = graphs[index], t-1
    n = g["sizes"][t+1]
    width = math.prod(g["sizes"][:t+1])
    stride = math.prod(g["sizes"][t+2:])
    block = n * stride
    # At layer five retain the full union for later branching and every
    # incomparable outcome set for each additional common move.
    layers = [[(int(term[k], 16),)] + [tuple(int(x, 16) for x in row)
               for row in sub[k]] for term, sub in zip(g["term"], later[index], strict=True)]
    for depth in range(4, t-1, -1):
        combined = []
        for parent, children in enumerate(g["raw"][depth]):
            arms = [layers[c][0][0] for c in children]
            union = reduce(or_, arms, 0)
            chain = [(union,)] + [maximal(m for c in children for m in layers[c][level])
                                  for level in range(len(layers[0]))]
            if depth != t:
                combined.append(chain)
                continue
            assert len(chain) == 7
            if not union:
                continue
            # Each word restriction repeats identically across unused suffixes.
            bottom = sum(1 << (z*stride) for z in range(n))
            for u in range(width):
                start = block*u
                if not (union >> start) & bottom:
                    continue
                def read(m):
                    return sum(1 << z for z in range(n) if m >> (start+z*stride) & 1)
                values = [max(((m >> start) & bottom).bit_count() for m in ms) for ms in chain]
                assert values == sorted(values, reverse=True) and values[-1] >= 1
                masks = [read(m) for m in arms]
                assert max(m.bit_count() for m in masks) == values[1]
                yield parent, u, masks, values
        layers = combined


def signature(query):
    return json.dumps(query["obs"], separators=(",", ":"))


census, samples, summary = [], [], []
for t in range(1, 5):
    gen = random.Random(29700+t)
    counts, sizes, losses = Counter(), Counter(), Counter()
    by_kind = {k: {} for k in ["gap", "choice", "delay", "same", "zero"]}
    spans, active = [], set()
    for i, g in enumerate(graphs):
        w = math.prod(g["sizes"][:t+1])
        n = g["sizes"][t+1]
        spans.append((counts["all"], w))
        counts["all"] += len(g["raw"][t])*w
        for j, u, masks, v in evaluate(i, t):
            active.add((i, j, u))
            counts["live"] += 1
            counts["full"] += v[1] == n
            sizes[n] += 1
            many = len(set(masks) - {0}) > 1
            counts["different"] += many
            counts["strict"] += any(0 < m.bit_count() < v[1] for m in masks)
            counts["joint"] += v[1] >= 2
            counts["late_loss"] += v[1] > v[-1]
            for c in range(7):
                counts["v"+str(c)] += v[c]
                if c:
                    losses[c] += v[c-1] > v[c]
            kind = ("gap" if v[0] > v[1] else "choice" if many else
                    "delay" if v[1] > v[-1] else "same")
            q = task(i, t, j, u, masks, v, kind)
            key = signature(q)
            last = q["obs"]["last"]
            if "O" in last:
                counts["o"] += 1
                if any("O" in ms for ms in q["arms"].values()):
                    counts["o_wins"] += 1
                    counts["o_partial"] += v[6] != n
            subset = by_kind[kind]
            if key in subset:
                assert subset[key]["arms"] == q["arms"] and subset[key]["values"] == v
            else:
                subset[key] = q
            census.append([i, t, j, u, n, v, masks])
    # Negative controls sampled from the actual zero population, uniformly
    # by parent-prefix before dropping duplicate physical jobs.
    while len(by_kind["zero"]) < 64:
        k = gen.randrange(counts["all"])
        i = max(j for j, (off, _) in enumerate(spans) if off <= k)
        offset, w = spans[i]
        j, u = divmod(k-offset, w)
        if (i, j, u) in active:
            continue
        q = task(i, t, j, u, [], [0]*7, "zero")
        by_kind["zero"][signature(q)] = q
    unique = {k: len(v) for k, v in by_kind.items()}
    for kind, subset in by_kind.items():
        jobs = list(subset.values())
        if kind == "same":
            jobs = gen.sample(jobs, min(64, len(jobs)))
        samples.extend(jobs)
    row = dict(k=t+5, counts=dict(counts), sizes=dict(sizes), loss=dict(losses), distinct=unique)
    summary.append(row)
    print(row, flush=True)
print("Jobs", len(samples))
write("census.jsonl.gz", census)
write("totals.jsonl", summary)
write("jobs.jsonl", samples)
