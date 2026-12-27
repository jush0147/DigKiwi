"""A separate, overlapping census of delayed digs on old Wide games."""
from search import *

@lru_cache(None)
def stream(panel,i):
    base,_=read(panel,i)
    return [(r['observation'],r['decision']['inputs']) for r in base]

def census(build):
    meta=[];tasks=[]
    for panel in ('dev','blind'):
        for i in range(64):
            tr=stream(panel,i)
            for t,(o,_) in enumerate(tr):
                if t<6 or o['remaining']<20 or not o['hold']:continue
                a=tr[t+1][0]
                if a['remaining']!=o['remaining']:continue
                clear=(sum(v.bit_count() for v in cap(o))+4-sum(v.bit_count() for v in cap(a)))//10
                meta.append(dict(panel=panel,i=i,t=t,g=o['garbage_rows'],clear=clear))
                tasks.append((o['current'],o['hold'],holes(o)[0],o['garbage_rows'],len(cap(o)),*cap(o)))
    raw=subprocess.check_output([build/'dig'],input=encode([*rules(),*tasks]),text=True)
    for e,line in zip(meta,raw.splitlines(),strict=True):
        moves=line.split()
        e.update(lower=sum(m.startswith('2:') for m in moves),upper=len(moves))
        yield e

def run(build,out,budget,k,flags):
    roots=list(census(build))
    table(out.parent/'windows.csv',roots)
    items=[]
    for e in roots:
        if not e['lower']:continue
        tr=stream(e['panel'],e['i'])[e['t']:]
        for j in range(2,k+1):
            items.append((e,task(dict(r=1,n=1),tr,j)))
    rows=batch(build,items,budget,flags)
    table(out,rows)
    print(out,len(roots),Counter((bool(x['lower']),bool(x['upper'])) for x in roots))
    print(len(rows),Counter(r['result'] for r in rows),sum(r['nodes'] for r in rows))
    first={}
    for r in rows:
        if r['result']=='route':first.setdefault((r['panel'],r['i'],r['t']),r['horizon'])
    print(len(first),Counter(first.values()))
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),sys.argv[5:])
