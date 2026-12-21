"""Compare necessary next-dig delays with legal constructive paths and observations."""
import csv, json, subprocess, sys
from pathlib import Path
from public import games, packet, encode, forms
from collections import Counter

def table(path,rows):
    with path.open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def measure(binary,folder):
    items=list(games())
    exits=[g[t+j] for _,_,t,j,k,g in items]
    assert all(not any(o['rows'][o['garbage_rows']+6:]) for o in exits)
    raw=encode([*forms(),*map(packet,exits)])
    data=[]
    for i,a,t,j,k,g in items:
        o=g[t+j]
        _,h,b,*_=packet(o)
        data.append(dict(i=i,arm=a,start=t,at6=j,at7=k,actual=k-j,sealed=int(b>>h&1)))
    timing=[]
    positive=[]
    for variant in [1,2,3,4,5,6,'direct']:
        direct=variant=='direct'
        args=[binary,'6','6','direct'] if direct else [binary,str(variant)]
        out=subprocess.check_output(args,text=True,input=raw).splitlines()
        print(variant,Counter(int(s[0]) for s in out),flush=True)
        name='direct' if direct else f'k{variant}'
        for i,(o,r,line) in enumerate(zip(exits,data,out,strict=True)):
            d,n,us,*trace=line.split()
            d=int(d)
            assert len(trace)==(d if d<7 else 0)
            r[name]=d
            r[name+'_nodes']=int(n)
            timing.append(dict(i=r['i'],arm=r['arm'],variant=name,us=us))
            if not direct:
                prev=r[f'k{variant-1}'] if variant>1 else 1+r['sealed']
                assert prev<=d<=min(7,r['actual'])
            else:
                assert d>=r['k6']
                r['upper']=min(d,r['actual'],7)
                if d<7:
                    positive.append([i,o,[list(map(int,a.split(','))) for a in trace]])
    table(folder/'costs.csv',data)
    table(folder/'timing.csv',timing)
    (folder/'direct.json').write_text(json.dumps(positive,separators=(',',':'))+'\n')

if __name__=='__main__':measure(sys.argv[1],Path(sys.argv[2]))
