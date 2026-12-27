"""When not digging reveals a and y, optimize the second lock before q."""
from twins import *

def solve(build,dst,level):
    ruleset=list(rules())
    def one(part):
        return subprocess.check_output([build/'late',str(level)],input=encode([*ruleset,*part]),text=True)
    items=[('817'+a+y,'OILSJO'+p) for a in '012345689' for y in '0123456789' if y!=a for p in 'ISTZL']
    with ThreadPoolExecutor(4) as pool:
        raw=''.join(pool.map(one,[items[i:i+5] for i in range(0,len(items),5)]))
    dump(dst/f'late{level}.gz',raw.encode())
    stats=Counter();seen=defaultdict(set)
    nodes=0
    for line in raw.splitlines():
        h,q,m,b,z=line.split(' | ')[0].split()
        assert (h,q) not in seen[m]
        seen[m].add((h,q))
        nodes+=int(z)
        stats[m]+=int(b).bit_count()*(8 if h[-2] in '09' else 17)*weight(h[-1])
    assert all(s==set(items) for s in seen.values())
    print('prep',level,'nodes',nodes,'first',len(stats),stats.most_common(5),flush=True)
    table(dst/f'late{level}.csv',[dict(first=m,numerator=z,rate=z/43520) for m,z in stats.most_common()])
if __name__=='__main__':solve(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
