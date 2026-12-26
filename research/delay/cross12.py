"""Independent geometry check for tightest impossibility certificates."""
from retro import *

def verify(src,build,dst):
    data={(i,j):job for i,j,o,job,q,h in cases(src)}
    by=defaultdict(dict)
    for r in csv.DictReader((dst/'retro.csv').open()):
        by[int(r['i'])][int(r['j'])]=r['result']
    tests=[]
    for i,r in by.items():
        j=min(j for j in range(8) if r[j]=='excluded')
        # No continuation after the earliest exclusion implies none
        # after any longer prefix with the same obligations.
        assert not any(r[k]=='witness' for k in range(j,8))
        tests.append((i,j))
        if r[-1]=='excluded':tests.append((i,-1))
    def one(key):
        result=subprocess.check_output([build/'retro-build/cross12'],text=True,input=encode([data[key]]))
        flag,n=map(int,result.split())
        assert flag!=1
        return dict(i=key[0],j=key[1],excluded=int(flag==0),visits=n)
    with ThreadPoolExecutor(4) as pool:records=list(pool.map(one,tests))
    table(dst/'cross.csv',records)
    print(len(records),sum(r['excluded'] for r in records),sum(r['visits'] for r in records))
    print([r for r in records if not r['excluded']])
    print(Counter((r[0],r[-1]) for r in by.values()))
if __name__=='__main__':verify(*map(Path,sys.argv[1:]))
