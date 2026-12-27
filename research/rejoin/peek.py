from windows import *

def tasks(src):
    for a in csv.DictReader((src/'pair.csv').open()):
        g=int(a['early'])
        if g>5:continue
        t=int(a['t'])
        o=stream(a['panel'],int(a['i']))[t+2][0]
        assert o['garbage_rows']==8
        yield a,o,(holes(o)[:g],o['current']+''.join(o['next']),*state(o))

def probe(build,src):
    items=list(tasks(src))
    blob=encode([*rules(),*(z[-1] for z in items)])
    raw=subprocess.check_output([build/'peek'],input=blob,text=True)
    rows=[]
    for (a,o,job),block in zip(items,raw.split('@\n')[:-1],strict=True):
        for j,line in enumerate(block.splitlines()):
            k,m,l,b,score,visits=map(int,line.split(' | ')[0].split())
            if j%6==0:r=dict(panel=a['panel'],i=a['i'],t=a['t'],g=a['early'],limit=k)
            r[['short','oracle','tall'][m]+['','_hi','_lo'][l]]=score
            if j%6==5:rows.append(r)
    print('jobs',len(items),'rows',len(rows),'value',sum(r['short_hi']<r['tall_lo'] for r in rows))
    table(src/'peek.csv',rows)
    dump(src/'peek.gz',raw.encode())
    for r in rows:
        if r['tall_hi']>0:print(r)
if __name__=='__main__':probe(*map(Path,sys.argv[1:]))
