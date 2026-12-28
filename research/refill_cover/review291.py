"""Audit raw first moves. Track both legal and per-word first masks on the SAME demands."""
from collections import Counter
from functools import cache
import gzip,json,math,subprocess

REF='45995dc20e2a4af88775e2333ba3cdee59dcc003:research/conditional_covers/evidence/'
def data(p):
    return subprocess.check_output(['git','show',REF+p])

def minimal(ms):
    return {m for m in ms if m and not any(q and q!=m and (q&m)==q for q in ms)}
def size(masks):
    @cache
    def solve(s):
        if not s:return 0
        r=min(s,key=int.bit_count)
        return 1+min(solve(tuple(m for m in s if not m>>i&1))
                     for i in range(r.bit_length()) if r>>i&1)
    return solve(tuple(sorted(masks)))

def keep(d,k,z):
    if k not in d or (len(z),z)<(len(d[k]),d[k]):d[k]=z

def compute(g):
    sizes=g['sizes']
    n=math.prod(sizes)
    term=g['term']
    edges=[[sum(1<<j for j in set(e)) for e in layer] for layer in g['raw']]
    full=(1<<len(term))-1
    top=edges[0][0]
    @cache
    def prev(t,s):
        return sum(1<<i for i,m in enumerate(edges[t]) if m&s)
    # Split all word indices by the boundary states which can serve them.
    leaf=[{(full,top):()} for _ in range(n)]
    for k in range(4):
        classes={0:(1<<n)-1}
        for i,v in enumerate(term):
            good=int(v[k],16)
            for s,m in list(classes.items()):
                if m&good:
                    classes[s|(1<<i)]=m&good
                    if m&~good:classes[s]=m&~good
                    else:del classes[s]
        for s,m in classes.items():
            anywhere=s
            for t in (4,3,2,1):anywhere=prev(t,anywhere)
            anywhere&=top
            while m:
                j=(m&-m).bit_length()-1
                keep(leaf[j],(s,anywhere),((j,6+k),))
                m&=m-1
    for t in (5,4,3,2,1):
        block=sizes[t]
        merged=[]
        for start in range(0,len(leaf),block):
            group=leaf[start]
            for line in leaf[start+1:start+block]:
                tmp={}
                for (a,b),x in group.items():
                    for (c,d),y in line.items():
                        keep(tmp,(a&c,b&d),x+y)
                group=tmp
            dest={}
            for (a,b),z in group.items():
                s=(a&top) if t==1 else prev(t-1,a)
                if not z and t!=1:s=(1<<len(edges[t-1]))-1
                keep(dest,(s,b),z)
            merged.append(dest)
        leaf=merged
    assert len(leaf)==sizes[0]
    return leaf

def example(g):
    assert g['sizes']==[3,2,1,7,6,5]
    def rank(word):
        i=0
        left='IOL'
        for p in word:
            if not left:left='IOTSZJL'
            i=i*len(left)+left.index(p)
            left=left.replace(p,'')
        return i
    def allowed(w,d):
        j=rank(w)
        s={i for i,v in enumerate(g['term']) if int(v[d-6],16)>>j&1}
        layers=[s]
        for layer in g['raw'][4:0:-1]:
            s={i for i,e in enumerate(layer) if s.intersection(e)}
            layers.insert(0,s)
        print(w,j,d,'first two layers',*[sorted(u) for u in layers[:2]])
        return layers
    a=allowed('LIOITO',8)
    b=allowed('LIOSIO',7)
    assert a[0]&b[0]==set(range(6,10)) and not a[1]&b[1]
    assert all(g['raw'][1][i] for i in a[0]&b[0])
    c=allowed('LIOJTS',7)
    e=allowed('LOISTJ',7)
    assert a[0]==c[0] and b[0]==e[0]

def main():
    count=Counter()
    proof=[]
    gs=gzip.decompress(data('graphs.jsonl.gz')).splitlines()
    results=data('results.jsonl').splitlines()
    with open('target/joint','w') as out:
        for g,row in zip(map(json.loads,gs),map(json.loads,results),strict=True):
            live=list(row['info'].items())
            assert list(row['info'])==sorted(row['info'],key='IOTSZJL'.index)
            if row['panel']=='reference' and row['i']==19:example(g)
            for u,table in enumerate(compute(g)):
                if not any(int(v[0],16) >> (u*math.prod(g['sizes'][1:])) &
                          ((1<<math.prod(g['sizes'][1:]))-1) for v in g['term']):continue
                letter,expected=live.pop(0)
                assert all(a&~b==0 for a,b in table)
                one=minimal({a for (a,b),z in table.items() if len(z)<=1})
                joint=minimal({a for a,b in table})
                naive=minimal({b for a,b in table})
                assert size(one)==int(expected['fixed'],16).bit_count()
                assert one=={int(k,16) for k in expected['one']}
                assert joint=={int(k,16) for k in expected['joint']}
                assert size(joint)==int(expected['safe'],16).bit_count()
                depth=max(min(len(z) for (s,_),z in table.items() if s==m) for m in joint)
                gap=min((len(z) for (a,b),z in table.items() if a!=b),default=0)
                fail=min((len(z) for (a,b),z in table.items() if not a and b),default=0)
                cost=size(naive)
                count['single_need',size(one)]+=1
                count['joint_need',size(joint)]+=1
                count['independent_need',cost]+=1
                count['new_constraints',joint!=one]+=1
                count['mask_disagreement',gap]+=1
                count['false_positive',fail]+=1
                count['minimal_support',depth]+=1
                count['wrong_constraints',naive!=joint]+=1
                count['wrong_number',cost!=size(joint)]+=1
                print(row['panel'],row['i'],letter,u,size(one),size(joint),cost,depth,gap,fail,
                      ','.join(map(hex,sorted(joint))),','.join(map(hex,sorted(naive))),file=out)
                for (a,b),z in sorted(table.items()):
                    if a!=b:proof.append([row['panel'],row['i'],letter,u,a,b,z])
            assert not live
    with open('target/witnesses','w') as f:
        for z in proof:print(json.dumps(z,separators=(',',':')),file=f)
    print('panels',len(gs),'discrepant pairs of masks',len(proof))
    for k,v in sorted(count.items()):print(*k,v)
if __name__=='__main__':main()
