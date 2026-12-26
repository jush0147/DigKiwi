"""Recompute marginal and joint results and replay every maximal lower witness."""
from atlas import *
from tree import build as make_tree

def analyse(build,dst,tag,obs,k):
    qs=[q for *_,q in obs]
    raw=solve(build,qs)
    assert raw==solve(build,qs,True)
    dump(dst/(tag+'.gz'),raw.encode())
    tree=(dst/'tree.txt').read_text()
    fast=search(build,tree,qs)
    data=[];rows=[];jobs=[];goals=[]
    for v,line,bounds in zip(obs,raw.splitlines(),fast,strict=True):
        i,t,actual,o,q=v
        lo,hi,p=decode(line)
        assert bounds==(lo,hi) and query(o,k)==q
        assert actual is None or lo>>actual&1
        for a,path in p.items():
            jobs.append((dict(o,next=o['next'][:4]+['I']),'',path))
            goals.append(a)
        data.append((v,(lo,hi,p)))
        rows.append(dict(i=i,index=t,actual=actual,lo=lo,hi=hi,box=envelope(lo),
                      maximal=' '.join(map(str,frontier(lo))),
                      conflict=int(not hi>>envelope(lo)&1),triple=int(21 in obstruction(lo) and not hi>>21&1)))
    table(dst/(tag+'.csv'),rows)
    def batch(start):
        count=0
        for goal,(steps,_,_) in zip(goals[start:start+256],check(jobs[start:start+256]),strict=True):
            assert sum(z['digs']<<(4-j) for j,z in enumerate(steps))==goal
            count+=len(steps)
        return count
    with ThreadPoolExecutor(4) as pool:
        locks=sum(pool.map(batch,range(0,len(jobs),256)))
    summary=dict(n=len(obs),exact=sum(l==h for _,(l,h,_) in data),witnesses=len(jobs),locks=locks,
        distinct=len({l for _,(l,h,_) in data if l==h}),
        conflict=sum(a['conflict'] for a in rows),triple=sum(a['triple'] for a in rows),
        exact_width=Counter(len(frontier(l)) for _,(l,h,_) in data if l==h))
    if tag=='old':
        old=list(csv.DictReader((SRC/'bounds.csv').open()))
        for r,a in zip(old,rows,strict=True):
            assert (int(r['i']),r['arm'])==(a['i'],('wide','sub')[a['index']])
            assert all(C[envelope(a[key])]==tuple(int(r[f'{key}{j}']) for j in range(1,6)) for key in ('lo','hi'))
        def lost(x,y):
            return [u['i'] for u,v in zip(x,y) if le(envelope(u['hi']),envelope(v['lo'])) and not subset(u['lo'],v['hi'])]
        summary['wide_loses']=lost(rows[1::2],rows[::2])
        summary['sub_loses']=lost(rows[::2],rows[1::2])
    else:
        summary['actual_maximal']=sum(r['actual'] in frontier(r['lo']) for r in rows if r['lo']==r['hi'])
    print(tag,summary,flush=True)
    return data,summary

def run(build,dst):
    dst.mkdir(parents=True,exist_ok=True)
    make_tree(dst)
    results={}
    obs=[(i,arm,None,o,q) for i,arm,o,q in panels(SRC)]
    _,results['old']=analyse(build,dst,'old',obs,4)
    broad=list(study())
    four,results['four']=analyse(build,dst,'four',broad,4)
    five=[]
    for i,tape in tapes():
        for t,r in enumerate(tape):
            o=r['observation']
            if eligible(o,r['decision']) and o['garbage_rows']>=5:
                act=sum((tape[u]['observation']['remaining']-tape[u+1]['observation']['remaining'])<<(4+t-u)
                        for u in range(t,t+5))
                five.append((i,t,act,o,query(o,5)))
    data,results['five']=analyse(build,dst,'five',five,5)
    for x,y in zip(data,(z for z in four if z[0][-1][3]>=5),strict=True):
        assert x[0][:2]==y[0][:2] and tuple(t&0x7fffffff for t in x[1][:2])==y[1][:2]
    atlas(build,data,dst)
    (dst/'counts.json').write_text(json.dumps(results,indent=2)+'\n')

if __name__=='__main__':run(*map(Path,sys.argv[1:]))
