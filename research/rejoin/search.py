"""Retrospective exact-match queries. Targets are observed after the action."""
from cases import *

def material(tr,t):
    o=tr[0][0]
    letters=''.join(x['current'] for x,_ in tr[:t])+tr[t][0]['current']+''.join(tr[t][0]['next'])
    known={}
    for j,(x,k) in enumerate(tr[:t+1]):
        assert x['current']+''.join(x['next'])==letters[j:j+6]
        off=o['remaining']-x['remaining']
        for a,v in enumerate(holes(x),off):assert known.setdefault(a,v)==v
    hs=''.join(known[j] for j in range(len(known)))
    assert all(a!=b for a,b in zip(hs,hs[1:]))
    return letters,hs

def state(o):
    return (o['hold'],o['garbage_rows'],len(cap(o)),*cap(o))

def task(e,tr,t):
    o,y=tr[0][0],tr[t][0]
    d=o['remaining']-y['remaining']
    q,hs=material(tr,t)
    return (e['r'],e['n'],t,d,hs[:d+1],q[:t],*state(o),*state(y))

def batch(build,items,budget,flags):
    ruleset=list(rules())
    def one(group):
        raw=subprocess.check_output([build/'join',str(budget),*flags],input=encode([*ruleset,*(k[1] for k in group)]),text=True)
        return raw.splitlines()
    out=[]
    with ThreadPoolExecutor(4) as p:
        for lines in p.map(one,[items[i:i+64] for i in range(0,len(items),64)]):out.extend(lines)
    rows=[]
    for (e,a),line in zip(items,out,strict=True):
        result,nodes,*moves=line.split()
        rows.append(dict(e,horizon=a[2],d=a[3],result=result,nodes=int(nodes),route=' '.join(moves)))
    return rows

def run(build,path,budget,k,flags):
    tasks=[(e,task(e,tr,t)) for e,tr in cases() for t in range(e['r']+1,k+1)]
    rows=batch(build,tasks,budget,flags)
    table(path,rows)
    print(path,len(rows),Counter(r['result'] for r in rows),sum(r['nodes'] for r in rows))
    for e,tr in cases():
        g=[r for r in rows if all(r[k]==v for k,v in e.items())]
        if e['picked']:print(e['panel'][0]+str(e['i']),e['j'],' '*e['r']+''.join(r['result'][0] if r['result']!='route' else '+' for r in g))
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),sys.argv[5:])
