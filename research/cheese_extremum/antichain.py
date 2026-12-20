"""Two bit-board DPs for the 100 garbage holes of the archived Flux 159."""
import csv
import gzip
import json
from pathlib import Path
import sys
from deletion import MOVES

SOURCE = Path(__file__).resolve().parent.parent / "neon_baseline/results/15818451016100473251.jsonl.gz"
MASKS = [[a | (b<<10) | (c<<20) for a,b,c in shapes] for shapes in MOVES]


def flux():
    cols = {}
    with gzip.open(SOURCE) as f:
        for record in map(json.loads,f):
            if "rows" not in record:
                continue
            for i,v in enumerate(record["rows"][:record["g"]][::-1]):
                pos = 100-record["remaining"]+i
                bit = 1023 ^ v
                assert bit.bit_count() == 1
                assert cols.setdefault(pos,bit) == bit
    assert len(cols) == 100
    return [cols[i].bit_length()-1 for i in range(100)]


def antichain(costs):
    # Sorted by deleted row count. At equal count any proper subset is first.
    # Index the surviving subsets by the bits they include.
    present = [0]*30
    all_ids = 0
    for s in sorted(costs, key=lambda x: (costs[x], x.bit_count(), x)):
        possible = all_ids
        forbidden = s ^ ((1<<30)-1)
        while possible and forbidden:
            bit = forbidden & -forbidden
            possible &= ~present[bit.bit_length()-1]
            forbidden ^= bit
        if possible:
            continue
        yield s,costs[s]
        idx = all_ids+1
        all_ids |= idx
        mask = s
        while mask:
            bit = mask & -mask
            present[bit.bit_length()-1] |= idx
            mask ^= bit


def advance(prev, hole, prune):
    before = {}
    for s,d in prev.items():
        a, b, c = s&1023, (s>>10)&1023, s>>20
        for x,k in ((s,d), (s>>10,d+1), (a|(c<<10),d+1), (s&1048575,d+1),
                    (c,d+2), (b,d+2), (a,d+2), (0,d+3)):
            if x & (1<<hole) == 0 and (x not in before or k < before[x]):
                before[x] = k
    after, count = {}, 0
    for s,d in (antichain(before) if prune else before.items()):
        count += 1
        for m in MASKS[hole]:
            if not s&m:
                t = s|m
                if t not in after or d < after[t]:
                    after[t] = d
    return after,count


def costs(word, prune):
    front = {0:0}
    for i,x in enumerate(word,1):
        front, count = advance(front,x,prune)
        f = min(10*d + s.bit_count() for s,d in front.items())-3*i
        yield f,count,len(front)


def run(directory):
    word = flux()
    total = [0,0]
    with (directory/"flux.csv").open("w",newline="") as f:
        rows = csv.writer(f, lineterminator="\n")
        rows.writerow("n hole F expanded output pruned_expanded pruned_output".split())
        for n, (a,b) in enumerate(zip(costs(word, False), costs(word, True)),1):
            assert a[0] == b[0]
            rows.writerow([n, word[n-1], *a, *b[1:]])
            total[0] += a[1]
            total[1] += b[1]
    print("Flux 159", n, "F", a[0], "expanded", *total)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
