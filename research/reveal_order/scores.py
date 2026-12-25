"""Exact comparisons for three-lock word masks in each action model."""
from collections import Counter,defaultdict
from functools import reduce
from itertools import permutations
from operator import or_
from pathlib import Path
import csv,gzip,json,sys
from sample import load,HERE,PREV,panel
WORDS=list(permutations(range(4)))

def groups(key):
    v=defaultdict(int)
    for j,w in enumerate(WORDS):v[key(w)]|=1<<j
    return list(v.values())

first=groups(lambda w:w[0])
pair=groups(lambda w:w[:2])
mask=groups(lambda w:tuple(sorted(w[:2])))

def recover(folder):
    lower,upper={},{}
    with gzip.open(folder/'physical.gz','rt') as f:
        paths={}
        for row in f:
            tag,*item=row.split()
            if tag=='@':
                k=tuple(map(int,item))
                assert k not in lower and not paths
                lower[k],upper[k]={},{}
            elif tag=='!':
                bits=int(item[0])
                key=tuple(item[1:4])
                assert not paths.get(key,0)&bits
                paths[key]=paths.get(key,0)|bits
            else:
                assert tag=='='
                m,n=map(int,item[:2]);p=tuple(item[2:])
                assert m==paths.pop(p,0) and not m&~n and p not in upper[k]
                lower[k][p]=m
                upper[k][p]=n
    assert not paths
    return lower,upper

def value(v,partition):
    return sum(max((h&part).bit_count() for h in v) for part in partition)

def remember_actions(vs):
    # The second placement can depend on a. At the third choice, keep the
    # placements and {a,b}, but forget which of the two types entered first.
    # Partition four possible first reveals among distinct second actions.
    dp={0:0}
    for v in vs:
        after=dict(dp)
        for subset in range(1,16):
            rows=sum(g for i,g in enumerate(first) if subset>>i&1)
            gain=value(v,[z&rows for z in mask])
            for used,base in dp.items():
                if subset&used:continue
                k=used|subset
                after[k]=max(after.get(k,0),base+gain)
        dp=after
    return dp[15]

def roots(moves):
    grouped=defaultdict(lambda:defaultdict(list))
    for (a,b,c),bits in moves.items():
        if bits:grouped[a][b].append(bits)
    result={}
    for a,choices in grouped.items():
        # With the first two moves fixed, the opportunities after a reveal add.
        vs=list(choices.values())
        f=max(h.bit_count() for v in vs for h in v)
        m=max(value(v,mask) for v in vs)
        d=max(value(v,pair) for v in vs)
        s=sum(max(value(v,[ab for ab in pair if ab&g]) for v in vs) for g in first)
        r=reduce(or_,(h for v in vs for h in v),0).bit_count()
        h=remember_actions(vs)
        assert f<=m<=d<=s<=r and m<=h<=s
        # Additional diagnosis. Repeat the optimistic score on lock two,
        # conditioned on the first reveal. Lock three already knows all
        # relevant information immediately AFTER the decision.
        ok=bad=0
        for g in first:
            alternatives=[((reduce(or_,v,0)&g).bit_count(),value(v,[ab for ab in pair if ab&g])) for v in vs]
            top=max(p for p,q in alternatives)
            ok+=max(q for p,q in alternatives if p==top)
            bad+=min(q for p,q in alternatives if p==top)
        assert bad<=ok<=s
        result[a]=dict(F=f,M=m,D=d,H=h,S=s,R=r,ok=ok,bad=bad)
    return result

def scores(moves):
    actions=roots(moves)
    best={t:max((v[t] for v in actions.values()),default=0) for t in 'FMDHSR'}
    best['C']=reduce(or_,moves.values(),0).bit_count()
    assert best['C']>=best['R']
    # If the root evaluator assumes full revelation after lock one, what
    # happens under the best possible STRICT continuation from that root?
    candidates=[v['S'] for v in actions.values() if v['R']==best['R']] or [0]
    best['best_tie']=max(candidates)
    best['worst_tie']=min(candidates)
    best['roll_best']=max([v['ok'] for v in actions.values() if v['R']==best['R']] or [0])
    best['roll_worst']=min([v['bad'] for v in actions.values() if v['R']==best['R']] or [0])
    for t in ['F','M','D']:
        best[t+'_tie']=max([v['S'] for v in actions.values() if v[t]==best[t]] or [0])
    return best

def summary(rows):
    counts=Counter()
    for v in rows:
        counts['cases']+=1
        counts['positive']+=int(v['S']>0)
        for key in 'FMDHSRC':counts[key]+=v[key]
        for a,b in [('M','F'),('D','M'),('S','D'),('S','H'),('H','M'),('S','M'),('S','F'),('R','S'),('C','R'),
                    ('S','best_tie'),('S','worst_tie'),('S','roll_best'),('S','roll_worst'),('S','F_tie'),('S','M_tie'),('S','D_tie')]:
            name=a+'_'+b
            delta=v[a]-v[b]
            assert delta>=0
            counts[name+'_count']+=int(delta>0)
            counts[name+'_sum']+=delta
            counts[name+'_max']=max(counts[name+'_max'],delta)
    return dict(counts)

def run(folder):
    panel_cache=panel()
    low,high=recover(folder)
    direct,outer=[load(folder,k) for k in ['direct','outer']]
    assert low.keys()==high.keys()==outer.keys()
    result=[]
    data={}
    for key,tbl in [('direct',direct),('lower',low),('upper',high),('outer',outer)]:
        data[key]={k:scores(tbl.get(k,{})) for k in panel_cache}
        for (i,t),row in data[key].items():
            result.append(dict(i=i,t=t,model=key,**row))
    for k in panel_cache:
        assert low.get(k,{}).keys()==outer.get(k,{}).keys()
        for p,h in outer.get(k,{}).items():
            assert not (direct.get(k,{}).get(p,0)&~low[k][p] | high[k][p]&~h)
        assert direct.get(k,{}).keys()<=outer.get(k,{}).keys()
    prev={tuple(a[:3]):int(a[3]) for row in (PREV/'results/playable.txt').read_text().splitlines() if (a:=row.split())}
    assert prev==low[27,73]==high[27,73]
    with (folder/'scores.csv').open('w') as f:
        out=csv.DictWriter(f,fieldnames=result[0].keys(),lineterminator='\n')
        out.writeheader();out.writerows(result)
    exact=[k for k in panel_cache if low.get(k)==high.get(k)]
    counts={name:summary(list(vals.values())) for name,vals in data.items()}
    counts['exact']=summary([data['lower'][k] for k in exact])
    counts['prefix_gaps']=[(*k,sum(x!=high[k][p] for p,x in low[k].items())) for k in low if low[k]!=high[k]]
    (folder/'summary.json').write_text(json.dumps(counts,indent=2)+'\n')
    print('exact',len(exact),counts['exact'])
    print('gaps',counts['prefix_gaps'][:12])

if __name__=='__main__':
    run(Path(sys.argv[1]))
