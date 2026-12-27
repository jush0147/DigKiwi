"""Optimize all first digs and responses before the last two disclosures."""
from twins import *

def collect(build,dst,level):
    ruleset=list(rules())
    def solve(part):
        return subprocess.check_output([build/'early',str(level)],input=encode([*ruleset,*part]),text=True)
    items=[x[:2] for x in worlds()]
    with ThreadPoolExecutor(4) as pool:
        raw=''.join(pool.map(solve,[items[i:i+4] for i in range(0,len(items),4)]))
    dump(dst/f'early{level}.gz',raw.encode())
    data=defaultdict(dict)
    count=0
    for line in raw.splitlines():
        h,q,m,n,b,g,mask,z,visits=line.split(' | ')[0].split()
        count+=int(visits)
        if int(b)<level:continue
        key=m,h,q[-2],n
        assert q[-1] not in data[key]
        data[key][q[-1]]=int(z)
    scores=defaultdict(list)
    for (m,h,p,n),v in data.items():
        assert len(v)==4
        scores[m,h,p].append((sum(v.values()),n))
    best=Counter()
    rows=[]
    for (m,h,p),entries in sorted(scores.items()):
        value,n=max(entries)
        scale=8 if h[-1] in '09' else 17
        best[m]+=scale*value
        rows.append(dict(move=m,h=h,p=p,best=n,score=value,weight=scale,choices=len(entries)))
    assert len(rows)==135
    table(dst/f'best{level}.csv',rows)
    print('level',level,'nodes',count,best,{k:v/43520 for k,v in best.items()},flush=True)

if __name__=='__main__':collect(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
