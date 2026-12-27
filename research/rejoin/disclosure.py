"""Reoptimize second and later actions after changing only Y's disclosure."""
from messages import *
def timing(build,dst,level):
    ruleset=list(rules())
    def solve(part):
        return subprocess.check_output([build/'timing',str(level)],input=encode([*ruleset,*part]),text=True)
    items=[(h[-1],q) for h,q,*_ in worlds()]
    with ThreadPoolExecutor(4) as pool:
        raw=''.join(pool.map(solve,[items[i:i+4] for i in range(0,len(items),4)]))
    dump(dst/f'timing{level}.gz',raw.encode())
    data=defaultdict(lambda:defaultdict(list))
    for line in raw.splitlines():
        a,q,m,n,g,b,z=line.split(' #')[0].split()
        data[m,a,q[-2]][n].append((int(g),int(b),int(z)))
    results=defaultdict(Counter)
    for (m,a,p),jobs in data.items():
        assert all(len(v)==4 for v in jobs.values())
        w=8 if a in '09' else 17
        for policy in ['before2','before3','before4','actual']:
            if policy=='before2' or (policy=='actual' and m[0]=='1'):
                v=sum(weight(str(y))*max(sum(b>>y&1 for g,b,z in rows) for rows in jobs.values()) for y in range(10))
            else:
                v=max(sum(points(z if policy=='before4' or (policy=='actual' and g==3) else b)
                          for g,b,z in rows) for rows in jobs.values())
            results[m][policy]+=w*v
    out=[dict(move=k,**a) for k,a in sorted(results.items())]
    table(dst/f'timing{level}.csv',out)
    print(out)
if __name__=='__main__':timing(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
