"""Freeze corrected outputs and check the old and new score tables, separately from timings."""
import csv,json,lzma,sys
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
from itertools import zip_longest
out=Path('corrected')
out.mkdir(exist_ok=True)
work=Path('target/ref/research')
write='--save' in sys.argv

def store(name,src):
    path=out/name
    if write:
        path.write_bytes(lzma.compress(src) if name.endswith('.xz') else src)
    data=lzma.open(path).read() if name.endswith('.xz') else path.read_bytes()
    assert data==src,name

for d,names in [
 ('slot_certificates', 'target/quick.txt'),
 ('double_return','points.csv bounds.csv summary.txt variants.txt reveal.txt alternatives.csv'),
 ('second_hole','points.csv stats.txt triggers.csv summary.txt frontier.txt frontier.jsonl target/choice.csv'),
 ('sharp_bound','target/cert target/guards'),
 ('window_code','target/rows target/menus target/functions target/packing target/cap target/fixed target/independent target/codebook')]:
    for f in names.split():
        name=Path(f).name
        if name in ['points.csv','summary.txt']:name=d+'_'+name
        if name in ['rows','functions','menus','alternatives.csv','triggers.csv']:name+='.xz'
        elif name=='packing':name+='.json'
        elif '.' not in name:name+='.txt'
        store(name,(work/d/f).read_bytes())

def rows(f):
    return list(csv.DictReader(open(f)))
def compare(d,a,b=None):
    before=rows(Path('..')/d/a)
    after=rows(work/d/(b or a))
    if d=="slot_certificates":
        # compare.py --partial substitutes 0 for the unused eager reference.
        for row in before+after:row.pop('eager')
        assert all(a[k]==b[k] for a,b in zip(before,after,strict=True) for k in a if k!='geometric_queries')
    assert len(before)==len(after)
    keys=list(before[0])
    selected=[i for i in range(len(before)) if before[i]!=after[i]]
    print(d,a,len(before),'changed',len(selected),'columns',{k:sum(r[k]!=s[k] for r,s in zip(before,after)) for k in keys if any(r[k]!=s[k] for r,s in zip(before,after))})
    if len(selected)<=50:print('indices',selected)
    return before,after

compare('slot_certificates','comparison.csv','target/comparison.csv')
compare('double_return','points.csv')
compare('double_return','bounds.csv')
old,new=compare('second_hole','points.csv')
for k in ['X','Y','blind','now']:
    assert all(int(a[k])<=int(b[k]) for a,b in zip(old,new))
    print(k,'gain from 0',[i for i in range(1842) if int(old[i][k])==0<int(new[i][k])])
compare('second_hole','triggers.csv')
compare('second_hole','choice.csv','target/choice.csv')
affected=[]
a=Counter()
for i,(o,r,n,h) in enumerate(zip_longest(lzma.open('../window_code/scores.xz'),open(work/'window_code/target/rows'),open('target/fixed'),open('target/interval'))):
    z=json.loads(r)
    if json.loads(o)!=z:affected.append(i)
    scores={(b,10*z['q'].index(q)+x):v for q,d in z['data'].items() for b,xy in d.items() for x,v in xy}
    exact={(b,j):l for b,j,l,u in json.loads(n)[2] if l==u}
    assert exact==scores,i
    a.update(positive=sum(bool(v)for row in scores.values()for v in row))
    for b,j,l,u in json.loads(h)[2]:
        truth=scores.pop((b,j),[0]*10)
        assert all(x<=t<=y for x,t,y in zip(l,truth,u)),i
        a.update(bounds=sum(v>0 for v in u),open=sum(x<y for x,y in zip(l,u)))
    assert not scores
print('first response score changes',len(affected),affected)
print('cross-check',i+1,a)
v=[list(map(int,l.split()))for l in open(work/'window_code/target/menus')]
p=[sum(F(r[i],r[2])for r in v)/len(v)for i in range(3,9)]
print('recovered (2 / 3)',*[100*float((a-p[0])/(p[-1]-p[0])) for a in p[1:3]])
