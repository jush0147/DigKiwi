"""After both handoffs, can ANY grounded move reach the next hole soon?"""
from policy5 import *

def exit5(src,forced,build,dst):
    jobs=[];rows=[]
    for i,tape in tapes(src):
        alt,other=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        if not alt:continue
        t=alt['t']
        free=[[[v['observation'],v['decision']['inputs']] for v in tape[t:]],other['trace']]
        locked=json.loads(gzip.decompress((forced/f'{i:02}.json.gz').read_bytes()))[0][1]
        for j,seq in enumerate(free+[g['trace'] for g in locked]):
            o=seq[6][0]
            hs,q,held,g,n,*cap=query(o,1)
            r=dict(i=i,arm=j,garbage=g,area=sum(v.bit_count() for v in cap),
                  buried=feature(cap,int(hs))[0])
            for k in (1,2,3):
                jobs.append(('0'*(k-1)+'1'+'0'*(5-k),hs,q,held,n,*cap))
                r['actual'+str(k)]=int(seq[6+k][0]['remaining']<o['remaining'])
            rows.append(r)
    raw=subprocess.check_output([build/'outer'],text=True,input=encode(jobs))
    lines=iter(raw.splitlines())
    for r in rows:
        for k in (1,2,3):
            yes,n=map(int,next(lines).split())
            assert r['actual'+str(k)]<=yes
            r['possible'+str(k)]=yes
            r['nodes'+str(k)]=n
    assert next(lines,None) is None
    table(dst/'access.csv',rows)
    for j in range(4):
        a=[r for r in rows if r['arm']==j]
        print(j,len(a),{k:sum(v[k] for v in a) for k in a[0] if k.startswith(('actual','possible','area','buried'))})
if __name__=='__main__':exit5(*map(Path,sys.argv[1:]))
