"""How many lost near-term opportunities can the existing Lift rule explain?"""
from window import *
sys.path.insert(0,str(ROOT/'reserve'))
from lift import costs,excludes
def evaluate(src,dst):
    rows=list(csv.DictReader((dst/'window.csv').open()))
    games={int(a['i']):a for a in csv.DictReader((src/'games.csv').open())}
    summary=Counter()
    for (i,arm,o,query),r in zip(panels(src),rows,strict=True):
        assert int(r['i'])==i and r['arm']==('wide','sub')[arm]
        hs,q,hold,_,_,*cap=query
        # Empty ordinary rows above the cap are known up through the fourth anchor.
        cost=costs(cap+[0]*4,list(map(int,hs)))
        if arm:
            _,g=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
            after=[v[0] for v in g['trace']]
            t=1
        else:
            after=[json.loads(v)['observation'] for v in gzip.decompress((src/f'{i:02}.jsonl.gz').read_bytes()).splitlines()[:-1]]
            t=int(games[i]['t'])+1
        assert o==after[t]
        for k in range(1,6):
            non_o=min(k,sum(c!='O' for c in hold+q[:k]))
            bound=max([0]+[j for j,x in enumerate(cost,1) if not excludes(x,k,j,non_o)])
            area=max([0]+[j for j,(_,n,_,_) in enumerate(cost,1) if j+n<=k])
            observed=min(4,o['remaining']-after[t+k]['remaining'])
            hi=int(r['hi'+str(k)])
            lo=int(r['lo'+str(k)])
            assert lo==hi and observed<=hi<=bound<=area
            r['area'+str(k)]=area
            r['lift'+str(k)]=bound
            r['actual'+str(k)]=observed
    for x,y in zip(rows[::2],rows[1::2]):
        diffs=[int(x['lo'+str(k)])-int(y['lo'+str(k)]) for k in range(1,6)]
        if diffs[0]<0 and diffs[-1]>0:summary['reversal']+=1
        if max(diffs)>0:summary['any_deadline']+=1
        if min(diffs)>=0 and max(diffs)>0:summary['weak_domination']+=1
        for kind in ('area','lift'):
            if any(int(x['lo'+str(k)])>y[kind+str(k)] for k in range(1,6)):
                summary[kind+'_any']+=1
            if int(x['lo5'])>y[kind+'5']:summary[kind+'_5']+=1
    table(dst/'bounds.csv',rows)
    print(summary)
if __name__=='__main__':evaluate(*map(Path,sys.argv[1:]))
