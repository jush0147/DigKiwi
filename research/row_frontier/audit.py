"""Check archived search transcripts, kinematics of first moves, and positive controls."""
from pathlib import Path
from collections import Counter
import csv
import hashlib
import json
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'last_chance'))
from physical import src, transition, shapes, TYPES, landings
from verify import advance
from make import source


def available(t):
    """All supported first moves and those also reachable with unit gravity."""
    o = src['obs'][t-114]
    g = o['garbage_rows']
    _, held, a, holes, queue = source(t)
    supported, reachable = [], []
    for letter in dict.fromkeys([queue[0],held]):
        for y in range(-1,len(a)+1):
            for (p,r,x),m in shapes.items():
                if TYPES[p]!=letter or (y==-1 and m[0]!=1<<holes[0]):
                    continue
                cells = tuple((g+y+i,j) for i,b in enumerate(m) for j in range(10) if b>>j&1)
                if any(o['rows'][i]>>j&1 for i,j in cells):
                    continue
                if not any(i==0 or o['rows'][i-1]>>j&1 for i,j in cells):
                    continue
                v = (p,r,x,y)
                supported.append(v)
                if cells in landings(tuple(o['rows']),g,letter,True):
                    reachable.append(v)
    return supported, reachable


def seam(t,omit):
    idx = t-114
    o, f = src['obs'][idx:idx+2]
    after = transition(tuple(o['rows']),o['garbage_rows'],o['remaining'],omit,True)
    assert after==(tuple(f['rows']),f['garbage_rows'],f['remaining'])
    assert [TYPES[omit[0]],f['hold']] in ([o['current'],o['hold']],[o['hold'],o['current']])
    assert f==advance(o,src['trace'][idx],src['q'][idx:],src['h'][30-o['remaining']:])


def read(folder,name,t):
    lines = [s.split() for s in (folder/name).read_text().splitlines()]
    case = f't{t}_159'
    assert lines.pop(0)==['B',case]
    supported, reachable = available(t)
    counts = Counter(TYPES[v[0]] for v in reachable)
    omit = None
    if lines[0][0]=='X':
        omit = tuple(map(int,lines.pop(0)[1:]))
        assert omit in reachable
        seam(t,omit)
        supported.remove(omit)
    tag,key,*end = lines.pop()
    assert tag=='E' and key==case
    n,r,done,blocked,motion,*cuts = map(int,end)
    assert r==0 and done in (0,1)
    m,expanded,reuse,work = lines.pop()
    assert m=='M'
    expanded,reuse,work = map(int,(expanded,reuse,work))
    assert sum(cuts[1::2])==work
    i=0
    prev=(1,0)
    while lines and lines[0][0]=='F':
        _,*data = lines.pop(0)
        v = list(map(int,data))
        assert tuple(v[:4])==supported[i] and v[6]==0
        assert prev[0]<v[4]<=n and prev[1]<=v[5]<=work
        prev=v[4:6]
        i+=1
    assert done==(i==len(supported))
    if done:
        assert prev[0]==n
    assert all(row[0]=='T' for row in lines)
    vals=[tuple(map(int,row[1:])) for row in lines]
    assert sum(v[3] for v in vals)==expanded and sum(v[2] for v in vals)==expanded+reuse
    assert sum(v[1] for v in vals)==n-int(n in (80000001,500000001))
    if not done:
        limits = (500000000,800000000) if name=='r129' else (80000000,140000000)
        assert n==limits[0]+1 or work==limits[1]+1
    return dict(t=t, omitted=omit, reachable=counts, supported_other=len(supported), finished_other=i,
                unfinished=None if done else supported[i], visits=n, projected=work, complete=bool(done),
                expanded=expanded, reused=reuse)


def controls(folder):
    ref = list(csv.DictReader(open(here.parent/'last_chance/results/windows.csv')))
    assert len(ref)==827
    rows=[]
    for cfg in ['40','41','50','51']:
        f=open(folder/('reg'+cfg),'rb')
        totals=Counter()
        for i,old in enumerate(ref):
            case=old['case']
            assert f.readline()==f'B {case}\n'.encode()
            sha=hashlib.sha256()
            count=0
            for line in f:
                if line.startswith(b'R '):
                    sha.update(line)
                    count+=1
                elif line.startswith(b'M '):
                    m=list(map(int,line.split()[1:]))
                elif line.startswith(b'E '):
                    break
                else:
                    assert line.startswith((b'T ',b'F '))
            end,key,*data=line.split()
            assert end==b'E' and key.decode()==case
            v=list(map(int,data))
            assert v[1]==count==int(old['gravity']) and v[2]==1 and sum(v[6::2])==m[2]
            assert sha.hexdigest()==old['reverse_sha256']
            totals.update(cases=1,positive=int(count>0),routes=count,nodes=v[0],expanded=m[0],reuse=m[1],work=m[2])
            if cfg=='40':
                rows.append([case,count,sha.hexdigest()])
            rows[i].extend([v[0],m[2]])
        assert not f.read()
        yield cfg,totals
    with open(folder/'windows.csv','w') as out:
        writer=csv.writer(out,lineterminator='\n')
        writer.writerow(['case','routes','sha256']+[f'{s}_{cfg}' for cfg in ['40','41','50','51'] for s in ('nodes','misses')])
        writer.writerows(rows)


def examples(folder):
    rows = list(csv.DictReader(open(folder/'surface.csv')))
    counts = {}
    for n in (6,5):
        part = [row for row in rows if int(row['O_cap'])==n]
        counts[n] = [len(part)]+[sum(int(z[f'n{i}'])>0 for z in part) for i in range(1,7)]
    data=json.load(open(folder/'examples.json'))
    assert len(rows)==407 and len(data)==19
    assert [(z['game'],z['t']) for z in data]==[(int(z['game']),int(z['t'])) for z in rows if int(z['n5'])]
    for z in data:
        o=z['o']
        h=[(1023^v).bit_length()-1 for v in reversed(o['rows'][:o['garbage_rows']])]
        # Deliberately different from the dummy refill sequence in the JS replay.
        while len(h)<o['remaining']:
            h.append((h[-1]+3)%10)
        q=o['current']+''.join(o['next'])+TYPES
        r=o['remaining']
        assert len(z['example']['steps'])==5
        for j,step in enumerate(z['example']['steps']):
            assert o['current']==q[j]
            assert step['piece']==(o['hold'] if step['keys'][0]=='Hold' else o['current'])
            after=advance(o,step['keys'],q[j:],h[r-o['remaining']:])
            assert o['remaining']-after['remaining']==step['digs']
            assert [v for v in after['rows'][after['garbage_rows']:] if v]==step['cap']
            o=after
        assert r-o['remaining']==z['target']-1
    return dict(survivors=counts,examples=len(data),routes=sum(z['paths'] for z in data),
                js_replays=sum(z['played'] for z in data))


folder=Path(sys.argv[1])
runs={}
for name,t in [('full131',131),('r130',130),('r129',129)]:
    v=runs[name]=read(folder,name,t)
    assert v['complete']==(t>=130)
    assert (v['omitted'] is None)==(t==131)
for name in ['ab40','ab41','ab50','ab51','nocache','static']:
    v=runs[name]=read(folder,name,131)
    assert v['omitted']==(6,2,6,0)
assert runs['ab51']['complete']
print(json.dumps(dict(runs=runs,examples=examples(folder),controls=dict(controls(folder))),indent=2))
