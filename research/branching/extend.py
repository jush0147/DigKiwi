"""Extend the same opening to seven digs within nine locks, on historical data only."""
import json,gzip,subprocess,sys,csv
from pathlib import Path
from study import forms,request,historical,PIECES
from rule import proposal,rank

def run(folder,binary):
    games=list(historical(36))
    instances=[]
    for row in gzip.open(folder/'pilot.jsonl.gz'):
        study=json.loads(row)
        i=study['i']
        for t,v in study['scans']:
            obs=games[i][t]
            o=obs['observation']
            g=o['garbage_rows']
            if g<7: continue
            q,h,mask,*_=request(o,obs['decision'])
            hs=h+str((1023^o['rows'][g-7]).bit_length()-1)
            items=v['moves']
            valid=v['valid'].bit_count()
            live=[k[7].bit_count() for k in items]
            instances.append((i,t,q,hs,mask,items,valid,live))
    tasks=[]
    def packet(q,h,mask,items):
        args=[q,h,mask,len(items)]
        for p,_,_,_,d,m,*_ in items:
            args.extend([m,d,PIECES.index(q[0] if q[1]==PIECES[p] else q[1])])
        return args
    tasks.extend(packet(q,h,mask,m) for i,t,q,h,mask,m,n,l in instances if max(l))
    raw=''.join(' '.join(map(str,v))+'\n' for v in [*forms(),*tasks])
    results=iter(subprocess.check_output([binary],input=raw,text=True).splitlines())
    out=[]
    for i,t,q,h,mask,m,n,l in instances:
        if max(l):
            k,*s=map(int,next(results).split())
        else:
            k,s=1,[0]*len(m)
        assert len(s)==len(m) and all(y*n<=x*k for x,y in zip(l,s))
        wide=next(j for j,row in enumerate(m) if row[-1])
        top=max(range(len(m)),key=lambda j:rank(m[j]))
        same=[s[j] for j in range(len(m)) if l[j]==max(l)]
        out.append(dict(i=i,t=t,n6=n,n7=k if max(l) else '',best6=max(l),wide6=l[wide],
                        wide7=s[wide],best7=max(s),lowest7=min(same),highest7=max(same),
                        selected7=s[top],nmax=len(same),threshold=int((max(l)-l[wide])*4>=n)))
    assert next(results,None) is None
    with (folder/'longer.csv').open('w') as f:
        w=csv.DictWriter(f,list(out[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    def profile(rows):
        return dict(n=len(rows),ties=sum(r['nmax']>1 for r in rows),
                    unequal=sum(r['highest7']>r['lowest7'] for r in rows),
                    full_range=sum(r['lowest7']==0 and r['highest7']==r['n7'] for r in rows),
                    disjoint=sum(r['best7']>r['highest7'] for r in rows),
                    loses_to_wide=sum(r['selected7']<r['wide7'] for r in rows),
                    wins_vs_wide=sum(r['selected7']>r['wide7'] for r in rows),
                    mean={key:sum(r[key]/(r['n7'] or 1) for r in rows)/len(rows)
                          for key in ('best7','highest7','lowest7','selected7','wide7')})
    summary=dict(all=profile(out),positive=profile([r for r in out if r['best6']]),
                 accepted=profile([r for r in out if r['threshold']]))
    (folder/'longer.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(summary)
if __name__=='__main__':run(Path(sys.argv[1]),sys.argv[2])
