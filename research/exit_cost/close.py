"""Close the remaining four intervals using motion and a projected O exclusion."""
import csv, json, subprocess, sys
from pathlib import Path
from public import games, forms, encode, packet, HERE
from measure import table
from check import Game

def close(folder,binary):
    with (folder/'costs.csv').open() as f: costs=list(csv.DictReader(f))
    obs=[g[t+j] for _,_,t,j,k,g in games()]
    direct={i:trace for i,o,trace in json.loads((folder/'direct.json').read_bytes())}
    raw=encode([*forms(),*map(packet,obs)])
    cage=subprocess.check_output([binary,'4','6','cage'],input=raw,text=True).splitlines()
    unresolved=[(int(r['i']),o,direct.get(i)) for i,(r,o) in enumerate(zip(costs,obs))
                if r['k4']!=r['direct'] and r['i']!='40']
    assert [i for i,o,path in unresolved]==[30,63,75]
    lines=subprocess.check_output(['node',HERE/'tucks.mjs'],input=json.dumps(unresolved),text=True)
    traces={r['i']:r for r in map(json.loads,lines.splitlines())}
    for i,o,_ in unresolved:
        play=Game(o)
        h=o['hold']
        path=traces[i]['route']
        assert len(path)<=6 and sum(s['digs'] for s in path)==1
        for s,p in zip(path,[o['current'],*o['next']]): h=play.play(p,h,s)
    (folder/'tucks.jsonl').write_text(lines)
    result=[]
    for r,line in zip(costs,cage,strict=True):
        lower,n,us,*_=line.split()
        i=int(r['i'])
        lo,hi=int(lower),int(r['direct'])
        assert int(r['k4'])<=lo<=hi
        if r['k4']!=r['direct'] and i!=40:
            hi=len(traces[i]['route'])
            if i==63:lo=max(2,lo)
        assert hi==lo<=int(r['actual'])
        result.append(dict(i=i,arm=r['arm'],k4=int(r['k4']),cage=int(lower),nodes=n,
                           exact=lo,at6=int(r['at6']),at7=int(r['at7'])))
    table(folder/'exact.csv',result)
    gaps=[v['at6']+v['exact']-u['at7'] for u,v in zip(result[::2],result[1::2],strict=True)]
    summary=dict(exact=len(result),at_least_7=sum(r['exact']==7 for r in result),
        tightened=[(r['i'],r['arm']) for r in result if r['cage']!=r['k4']],
        total_clipped=[sum(r['exact'] for r in result[a::2]) for a in range(2)],
        gap_vs_observed_wide=sum(gaps),later=sum(x>0 for x in gaps),equal=sum(x==0 for x in gaps))
    print(summary)
    (folder/'exact.json').write_text(json.dumps(summary,indent=2)+'\n')

if __name__=='__main__':close(Path(sys.argv[1]),sys.argv[2])
