"""Check all three passes in canonical order. Keep all positive witnesses."""
import csv
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path
from lookup import WORDS, BAGS

src, out = map(Path,sys.argv[1:])
shards = 4
reflect = str.maketrans('JLSZ','LJZS')
mirror = [BAGS.index(b.translate(reflect)) for b in BAGS]
bags = [b.encode() for b in BAGS]
with open('../slice_bounds/data/aba_moves.txt') as f:
    aba = {(int(h),bag.encode()) for bag,h,_ in map(str.split,f)}
assert len(aba)==13312
names = ('legal','ground','straight')
methods = ('reflect','relax','low')
files = {(m,j):open(src/f'{m}{j}','rb') for j in range(shards) for m in methods}
counts = Counter()
weighted = Counter()
hist = Counter()
examples = {}
rates = [1]+[2]*8+[1]
results = {}
control = {}
def write_rows(name,headers):
    f = (out/name).open('w')
    w = csv.writer(f,lineterminator='\n')
    w.writerow(headers)
    return f,w

by,rows = write_rows('holes.csv',['holes']+[f'{k}{n}' for k in names for n in range(3,8)])
with (src/'all.txt').open('wb') as archive:
    for j in WORDS:
        shard = j%shards
        ctrl = files['reflect',shard].readline().strip()
        lower = files['relax',shard].readline().strip()
        assert len(lower)==len(ctrl)==14400
        control[j] = ctrl
        results[j] = lower
        source = files['low',shard]
        a,b,c = j//100,j//10%10,j%10
        mass = Fraction(rates[a]*rates[b]*rates[c],18*(18-rates[a])*(18-rates[b])*4800)
        local = Counter()
        for i,bag in enumerate(bags):
            line = source.readline()
            h,bid,raw = line.split(b' ',2)
            assert j==int(h) and bag==bid and b'?' not in raw
            u,r,g,v,m = raw.split()
            assert g<=v<=u and v+g+u==lower[3*i:3*i+3],(j,bag)
            if a==c:
                assert v>=b'4' and (v==b'4')==((j,bag) in aba)
            archive.write(raw)
            key = (int(v),int(g),int(u))
            local[key]+=1
            if key not in examples:
                examples[key]=line.decode().strip()
        totals = Counter()
        for key,k in local.items():
            v,g,u = key
            counts['total'] += k
            hist[key] += k
            for label,n in zip(names,key):
                totals[label,n] += k
            tests = {'sonic_gain':u>v,'teleport_gain':v>g,
                     'hard_over6_legal3':u==7 and v==3,
                     'legal_over6_ground3':v==7 and g==3,
                     'legal_over6':v==7, 'legal3':v==3}
            for label,ok in tests.items():
                if ok:
                    weighted[label] += mass*k
                    counts[label]+=k
            if a==c:
                counts[f'ABA_{v}']+=k
        rows.writerow([f'{j:03}']+[totals[label,n] for label in names for n in range(3,8)])
by.close()
assert all(not f.read(1) for f in files.values())
assert counts['total']==3888000

pairs,w = write_rows('mirror.csv',['holes','bag','legal','reflected_holes','reflected_bag',
                                     'reflected_legal','ground_both','straight_both'])
differences = Counter()
for j in WORDS:
    x,y = results[j],results[999-j]
    for i,z in enumerate(mirror):
        # Equal shape costs and exact reversal of I kick priority control.
        l,r = x[3*i:3*i+3],y[3*z:3*z+3]
        assert l[1:]==r[1:]
        assert control[j][3*i:3*i+3]==r,(j,BAGS[i],l,r)
        if j<500 and l[0]!=r[0]:
            v,g,u = l.decode()
            other = r.decode()[0]
            differences[f'{v}/{other}']+=1
            w.writerow([f'{j:03}',BAGS[i],v,f'{999-j:03}',BAGS[z],other,g,u])
pairs.close()
data = {
    'counts':dict(counts),
    'ideal_rounded':{k:[str(v),float(v)] for k,v in sorted(weighted.items())},
    'mirror_pairs':dict(differences),
    'marginal':{k:[sum(n for key,n in hist.items() if key[i]==v) for v in range(3,8)]
                for i,k in enumerate(names)},
    'legal_ground_straight':{''.join(map(str,key)):hist[key] for key in sorted(hist)},
    'examples':{''.join(map(str,key)):examples[key] for key in sorted(hist)}
}
with (out/'summary.json').open('w') as f:
    print(json.dumps(data,indent=2),file=f)
print(data['counts'],data['mirror_pairs'])
