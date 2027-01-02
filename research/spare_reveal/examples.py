"""Check the two-merge obstruction, the opening reversals and the 45 pair witnesses."""
import csv,gzip,json,sys
from collections import Counter,defaultdict
from itertools import combinations
from pathlib import Path
from direct import mass
from forward import check,expand
from symbols import analyze,describe,ALL,same_color,emit

folder=Path(sys.argv[1])
def load(i):
    if i in [50,37,11,114,79]:return json.load(gzip.open(folder/f'ex{i}.data.gz'))
    if i==117:return json.load(gzip.open(folder/'context.json.gz'))
    return json.load(open(folder/f'ex{i}.json'))

out={}
data={}
for i in [54,126,84,127,94,38,50,37,11,114,79]:
    z=load(i)
    t=z['result']
    o=z['o']
    curve=check(o,z['items'],t,Counter())
    data[i]=list(expand(o,z['items'],t,Counter()))
    stats=json.load(gzip.open(folder/f'ex{i}.json.gz'))['stats']
    out[i]=dict(source=z['source'],t=o['locked'],unit=t['unit'],best=t['best'],curve=curve,stats=stats)

# All 45 single pair mergers are harmless. Two simultaneous ones are not.
z=load(126)
assert z['result']['best'][6]==2176
ok=analyze(data[126],z['result'])
left=ALL^(same_color[3,8]|same_color[6,8])
right=ALL^(same_color[1,3]|same_color[1,6])
assert ok==left|right
assert all(mass(data[126],3,[p])==2176 for p in combinations(range(10),2))
assert mass(data[126],3,[(1,3),(6,8)])==2108
assert mass(data[126],3,[(1,3,8)])==2108
# Sets for each response at R=7 after the first S piece.
replies=defaultdict(lambda:defaultdict(set))
for history,w,r,s,jr,js,e,l in data[126]:
    moves=[m for m,*_ in history]
    if r!=7 or moves[0]!=12800:continue
    if moves[1] in [21250,20995]:
        assert (jr,js)==(1,2)
        replies[moves[1]][moves[2]].add(s)
assert replies=={21250:{576:{1,5},26144:{3,5,6}},20995:{576:{5,8},26144:{3,5,6}}}
out[126].update(symbols=describe(ok),doubleMerge=2108,
    moves={m:{j:sorted(s)for j,s in v.items()}for m,v in replies.items()})

# In #441 start 54, a single shared dig and just one bit on the following dig suffice.
assert mass(data[54],3,[(3,4),(0,1,2,5,6,7,8,9)])==606
choices=defaultdict(lambda:defaultdict(set))
for history,w,r,s,jr,js,e,l in data[54]:
    a=[m for m,*_ in history]
    if a[0]==12289:
        assert a[1]==9280 and jr==js==1
        choices[r][a[2]].add(s)
out[54]['moves']={r:{j:sorted(s)for j,s in v.items()}for r,v in choices.items()}

assert {m:(v[4],v[5],v[6])for m,v in load(84)['result']['head']if v[6]>=1590}=={
     4290:(1494,1630,1630),608:(1590,1590,1760)}
assert load(127)['result']['best'][9:12]==[408,544,612]
a=load(117)
four=[t for t in a['trace'] if t['s'][2]<t['s'][4]]
assert len(four)==1 and four[0]['s']==[144,212,246,262,262]
out[117]=dict(source=a['source'],t=a['o']['locked'],branch=four[0])

# Small set cover chosen after exploration. The proof only needs coverage.
cases={50,37,11,114,79}
def selected(x):
    i=int(x['i'])
    return i in cases and out[i]['source']==x['source'] and out[i]['t']==int(x['t'])
rows=[x for x in csv.DictReader(open(folder/'history.csv'))if selected(x)]
assert len(rows)==5
uncovered={str(i)+str(j) for i,j in combinations(range(10),2)}
proof=[]
while uncovered:
    x=max(rows,key=lambda r:len(uncovered.intersection(r['pairs'].split())))
    pairs=uncovered.intersection(x['pairs'].split())
    assert pairs
    i=int(x['i'])
    z=load(i)
    t=z['result']
    assert x['source']==z['source'] and int(x['t'])==t['t']
    assert mass(data[i],t['g'],[])==t['best'][6]
    for pair in sorted(pairs):
        score=mass(data[i],t['g'],[tuple(map(int,pair))])
        assert score<t['best'][6]
        proof.append(dict(first=pair[0],second=pair[1],source=x['source'],i=i,t=t['t'],
                          unit=t['unit'],full=t['best'][6],merged=score))
    uncovered-=pairs
assert len(proof)==45
emit(folder/'pairs.csv',proof)
print(json.dumps(out,indent=2))
