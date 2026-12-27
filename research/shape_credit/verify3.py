"""Secondary audit of the preserved difference and all extension bits."""
from twins import *
from collections import Counter

def different(a,b):
    assert len(a)==len(b)
    assert all(x.bit_count()==y.bit_count()for x,y in zip(a,b))
    return [(x^y) for x,y in zip(a,b)if x!=y]

def extra(b,s,d):
    d.mkdir(exist_ok=True,parents=True)
    cases=R.read(s/'chosen.gz')
    poses={};queries=[];requests=[];labels=[]
    for i,z in enumerate(cases):
        if not z:continue
        o=tape(s,i)[z['t']]['observation']
        a,v=z['opts']
        delta=different(a['cap'],v['cap'])
        assert delta
        for j,x in enumerate([a,v]):
            for key in x['exact']:
                moves=key.split()[1:]
                requests.append((o,'',[x['m'],*moves]))
                labels.append((i,j,key))
            for r,p in enumerate(PIECES):
                if z['mask']>>r&1:
                    queries.append((i,j,p,int(x['mask']>>r&1),(z['h'],z['q']+p,z['held'],len(x['cap']),*x['cap'])))
    for k in range(0,len(requests),180):
        for label,(steps,g,h) in zip(labels[k:k+180],check(requests[k:k+180]),strict=True):
            poses[label]=[z['cap']for z in steps]
    routed=[]
    for i,z in enumerate(cases):
        if not z:continue
        a,v=z['opts']
        delta=different(a['cap'],v['cap'])
        for key,m in a['exact'].items():
            hi=poses[i,0,key];lo=poses[i,1,key]
            assert all(different(x,y)==delta for x,y in zip(hi,lo,strict=True))
            routed.append([i,key,m,v['exact'][key],hi,lo])
    R.write(d/'transport.gz',routed)
    data=encode([*list(rules())[162:],*[q[-1]for q in queries]])
    raw=subprocess.check_output([b/'art_cycle'],input=data,text=True)
    results=[]
    for (i,j,p,expected,_),line in zip(queries,raw.splitlines(),strict=True):
        outer,n,sky,k=map(int,line.split())
        assert expected<=sky<=outer
        results.append(dict(i=i,arm=j,letter=p,exact=expected,free=outer,free_nodes=n,sky=sky,sky_nodes=k))
    table(d/'relaxed.csv',results)
    gains=[]
    for i,z in enumerate(cases):
        if not z:continue
        a,v=z['opts']
        for r,p in enumerate(PIECES):
            if (a['mask']^v['mask'])>>r&1:
                q,=[x for x in results if x['i']==i and x['arm']==1 and x['letter']==p]
                gains.append(q)
    def report(rows):
        return dict(count=len(rows),exact=sum(z['exact']for z in rows),free=sum(z['free']for z in rows),sky=sum(z['sky']for z in rows))
    res=dict(routes=len(routed),trials=report(results),extra_letters_on_lo=report(gains))
    print(res)
    (d/'extra.json').write_text(json.dumps(res,indent=1)+'\n')
if __name__=='__main__':extra(*map(Path,sys.argv[1:4]))
