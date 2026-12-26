"""Verify one concrete path for each covered (case, fresh pair) in the union."""
from execute import *
from policy import PAIRS

def audit_pairs(build,dst):
    requests=[];ids=[]
    for (k,r,o,_,_),(_,ends,masks,s) in zip(games(),load_data(build),strict=True):
        d=r['remaining']-o['remaining']
        src,hs,*_=packet(o,d)
        count=0
        for j,ab in enumerate(PAIRS):
            idx=next((q for q in [s['cover'],*range(len(ends))] if masks[q][0]>>j&1),None)
            if idx is None:continue
            e=ends[idx]
            requests.append(e.query(2,int(hs[-1]),src[e.t-2:]+ab))
            ids.append((k,d,o,src[-1]+ab,e))
            count+=1
        assert count==s['oracle']==s['adaptive']
    paths=reach(build,requests)
    assert all(paths)
    checks=[(o,extra,(*e.path,*p)) for (_,d,o,extra,e),p in zip(ids,paths,strict=True)]
    result=[]
    for j in range(0,len(checks),400):
        for (k,d,o,extra,e),(v,g,hold) in zip(ids[j:j+400],check(checks[j:j+400]),strict=True):
            ds=[s['digs'] for s in v]
            assert d+sum(ds[:5])>=6 and d+sum(ds[:e.t-3])==7 and ds[e.t-4]
            assert d+sum(ds)==8 and ds[-1] and len(ds)<=9
            result.append([*k,extra[1:],e.t,[s['keys'] for s in v]])
    print('pair witnesses',len(result),'locks',sum(len(r[-1]) for r in result))
    dump(dst/'pairs.json.gz',(json.dumps(result,separators=(',',':'))+'\n').encode())
if __name__=='__main__':audit_pairs(*map(Path,sys.argv[1:]))
