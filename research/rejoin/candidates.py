"""Separate the observations used to propose a menu from those used to choose."""
from collections import Counter, defaultdict
import csv
import gzip
from itertools import combinations
from pathlib import Path
import sys

def events(dst):
    # Translate the independent masks into replayable landing names.
    shapes = {}
    raw = gzip.decompress((dst/'menus.gz').read_bytes()).decode()
    for line in raw.splitlines():
        if line.startswith('8 6 '):
            head, example, *_ = line.split(' | ')
            tag = head.split()[2]
            token = example.split()[1]
            assert shapes.setdefault(tag, token) == token
    assert len(shapes) == 33
    sky = gzip.decompress((dst/'sky.gz').read_bytes()).decode()
    for line in sky.splitlines():
        h, q, k, visits, *entries = line.split()
        if k != '6':
            continue
        masks = {}
        for entry in entries:
            name, value = entry.split('=')
            masks[shapes[name]] = int(value)
        assert len(masks) == len(entries)
        if h == '178' and q == 'LSJOLT':
            assert masks['0,1,2,1'] == 762 and masks['0,1,5,1'] == 734
            assert all(b & (1 << 6) == 0 for m,b in masks.items() if m.startswith('6,'))
        for y in range(10):
            if str(y) == h[-1]:
                continue
            weight = (8 if h[-1] in '09' else 17) * (1 if y in (0,9) else 2)
            yield h[-1]+q[-2:]+str(y), weight, [m for m,b in masks.items() if b >> y & 1]

def menu(group):
    # A bit indexes one full (a,p,q,Y) in this observation class.
    support, scales = Counter(), Counter()
    for i, (_, w, actions) in enumerate(group):
        scales[w] |= 1 << i
        for m in actions:
            support[m] |= 1 << i
    def value(moves):
        cover = 0
        for m in moves:
            cover |= support[m]
        return sum(w * (cover & bits).bit_count() for w,bits in scales.items())
    best = []
    for size in range(1, 4):
        # Keep the first optimum at the smallest cardinality. An empty
        # menu only records a class with no successful continuation.
        for actions in combinations(sorted(support), size):
            if value(actions) > value(best):
                best = actions
        yield value(best), ' '.join(best)

def run(dst):
    data = list(events(dst))
    assert len(data) == len({s for s,w,m in data}) == 1620
    assert sum(w for s,w,m in data) == 43520
    full = sum(w for s,w,m in data if m)
    assert full == 34668
    with (dst/'shortlists.csv').open('w') as file, (dst/'by_holes.csv').open('w') as pairs:
        scores = csv.writer(file,lineterminator='\n')
        lookup = csv.writer(pairs,lineterminator='\n')
        scores.writerow(['observed','classes','one','two','three'])
        lookup.writerow(['a','Y','possible','single','single_move','pair','moves'])
        for index in range(16):
            use = [i for i in range(4) if index >> i & 1]
            label = ''.join('apqY'[i] for i in use) or 'constant'
            groups = defaultdict(list)
            for row in data:
                groups[''.join(row[0][i] for i in use)].append(row)
            totals = [0]*3
            sizes = Counter()
            for key, group in sorted(groups.items()):
                results = list(menu(group))
                for i,(v,_) in enumerate(results):
                    totals[i] += v
                if label == 'aY':
                    assert len(group) == 20 and len({w for s,w,m in group}) == 1
                    v,one = results[0]
                    z,two = results[1]
                    scale = group[0][1]
                    count = sum(bool(m) for s,w,m in group)
                    assert z == count * scale
                    assert all(not m or set(two.split()).intersection(m) for s,w,m in group)
                    sizes[len(two.split())] += 1
                    lookup.writerow([*key,count,v//scale,one,z//scale,two])
            if label == 'aY':
                assert totals == [34090,full,full]
                print('Actions per hole pair',sorted(sizes.items()))
            if label == 'apq':
                assert totals == [26823,34181,full]
            scores.writerow([label,len(groups),*totals])
        assert totals == [full]*3

if __name__ == '__main__':
    run(Path(sys.argv[1]))
