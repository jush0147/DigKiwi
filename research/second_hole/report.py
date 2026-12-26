from collections import defaultdict, Counter
from fractions import Fraction as F
from itertools import zip_longest
import json,csv
from score import readlines

def rows(path):
    for r in csv.DictReader(open(path)):
        yield {k:v if k in ('act','source','id') else int(v) for k,v in r.items()}

def mean(data,k):
    return float(100*sum(F(a[k],a['den']) for a in data)/len(data))

def game(r):
    return r['source'],r['id'].split('.')[1]

d=list(rows('points.csv'))
print('group, n, X positive, Y positive, conflict, immediate loss, blind loss, X Y YatX XatY now blind (%)')
for tag in ['all','dev','trial',3,4,5]:
    part=[r for r in d if tag in ['all',r['source'],r['g']]]
    print(tag,len(part),sum(v['X']>0 for v in part),sum(v['Y']>0 for v in part),
          *(sum(v['Y']!=v[k] for v in part) for k in ['YatX','now','blind']),
          *(f'{mean(part,k):.6f}' for k in ['X','Y','YatX','XatY','now','blind']))
for k in ['YatX','now','blind']:
    who=[r for r in d if r[k]<r['Y']]
    print(k,'games',len({game(r) for r in who}),'all lost',sum(r[k]==0 for r in who),
          'worst',max((float(F(r['Y']-r[k],r['den'])),r['idx']) for r in who))
print('reveals',sum(81*len(a['q']) for a in readlines('roots')))
print('direct and blind loss overlap',sum(v['Y']>max(v['now'],v['blind']) for v in d))
print('native keys',sum(int(l.split()[-2]) for l in open('native.txt')))
sets=defaultdict(list)
for r,a in zip_longest(rows('triggers.csv'),readlines('short')):
    assert (r['idx'],r['act'])==(a['idx'],a['act'])
    if a['observed']:
        assert all(r[k]==d[r['idx']][k] for k in r if k!='act')
    sets[r['idx']].append(r)
    if r['idx']!=92:assert r['g']==3 and r['X']==r['XatY'] and r['Y']==r['YatX']
summary=[]
for i,rs in sets.items():
    x=max(v['X'] for v in rs)
    y=max(v['Y'] for v in rs)
    yx=max(v['YatX'] for v in rs if v['X']==x)
    xy=max(v['XatY'] for v in rs if v['Y']==y)
    assert (x==xy)==(y==yx)
    summary.append(dict(idx=i,n=len(rs),den=rs[0]['den'],X=x,Y=y,YatX=yx,XatY=xy))
with open('target/choice.csv','w') as f:
    w=csv.DictWriter(f,fieldnames=list(summary[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(summary)
print('example',*[v for v in summary if v['idx'] in (92,480)])
d3=[v for v in summary if v['idx']!=92]
lost=[v for v in d3 if v['Y']>v['YatX']]
print('g3 optimize a',len(d3),'actions',sum(v['n'] for v in d3),'positive',sum(r['Y']>0 for r in d3),
      'loss',len(lost),'games',len({game(d[v['idx']]) for v in lost}),'max',max((float(F(v['Y']-v['YatX'],v['den'])),v['idx']) for v in lost))
print('X Y YatX XatY',*(f'{mean(d3,k):.6f}' for k in ['X','Y','YatX','XatY']))
counts=Counter()
conf=set()
for i,x,y,q,n,p,odd in map(json.loads,open('frontier.jsonl')):
    g=d[i]['g']; conf.add(i)
    counts[g]+=1
    if odd:counts['nonconvex',g]+=1
assert conf=={r['idx'] for r in d if r['Y']!=r['YatX']}
print('conflicts',counts)
