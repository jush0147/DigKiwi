"""How much of the next hole must the policy use for the first decision?"""
from twins import *
from itertools import combinations
from functools import reduce
from operator import or_

def points(mask):return mask.bit_count()*2-(mask&1)-(mask>>9)
def group(mask):return ''.join(str(i) for i in range(10) if mask>>i&1)
def union(xs):return reduce(or_,xs,0)

def tables(build,dst):
    draws=list(worlds())
    raw=subprocess.check_output([build/'peek','menu'],input=encode([*rules(),*draws]),text=True)
    dump(dst/'menus.gz',raw.encode())
    raw=raw.split('@\n')
    assert raw.pop()==''
    results=defaultdict(dict)
    for (h,q,*_),block in zip(draws,raw,strict=True):
        for line in block.splitlines():
            g,k,m,b=line.split(' | ')[0].split()
            out=results[int(g),h,q,int(k)]
            assert m not in out
            out[m]=int(b)
    jobs=encode([*list(rules())[162:],*(r[:2] for r in draws)])
    for flags,tag in [([], 'ground'),(['sky'],'sky')]:
        out=subprocess.check_output([build/'art',*flags],input=jobs,text=True)
        dump(dst/(tag+'.gz'),out.encode())
        gap=0
        n=0
        for line,r in zip(out.splitlines(),csv.DictReader((dst/'twins.csv').open()),strict=True):
            h,q,k,visits,*v=line.split()
            assert (h,q,k)==(r['h'],r['queue'],r['limit'])
            up={z.split('=')[0]:int(z.split('=')[1]) for z in v}
            lo=results[3,h,q,int(k)]
            assert lo==results[8,h,q,int(k)]
            assert all((up[m]&b)==b for m,b in lo.items())
            if flags:assert up==lo
            n+=len(up)
            opt=max([points(b) for b in up.values()]+[0])
            cover=points(union(up.values()))
            gap+=int((opt,cover)!=(int(r['short']),int(r['tall'])))
        print(tag,'positive entries',n,'different scores',gap,flush=True)

def best_codes(menus):
    # Each contribution is an integer in units of 1/43520.
    # w(a)/(16*20*(18-w(a))) is either 8/43520 or 17/43520.
    worth=[0]*1024
    sums=Counter()
    required=Counter()
    for w,options in menus:
        opts=set(options) or {0}
        total=union(opts)
        for bits in range(1,1024):worth[bits]+=w*max(points(bits&b) for b in opts)
        if not total:required[0]+=1
        for j in range(1,4):
            val=max(points(union(z)) for z in combinations(opts,min(j,len(opts))))
            if val==points(total) and total and (j==1 or prev<val):required[j]+=1
            prev=val
            sums[j]+=w*val
        assert prev==points(total)
    @lru_cache(None)
    def solve(mask,k):
        if not mask:return (0,())
        if k==1:return worth[mask],(mask,)
        head=mask&-mask
        best=0,()
        part=mask
        while part:
            if part&head:
                v,others=solve(mask^part,k-1)
                best=max(best,(worth[part]+v,(part,)+others))
            part=(part-1)&mask
        return best
    stable={}
    for k in range(1,11):
        v,groups=solve(1023,k)
        stable[k]=dict(numerator=v,groups=[group(z) for z in groups])
        if v==sums[3]:break
    assert stable[1]['numerator']==sums[1] and v==sums[3]
    shared=[z for z in range(1,1024) if worth[z]+sum(worth[1<<j] for j in range(10) if not z>>j&1)==v]
    maximal=[group(z) for z in shared if not any(z!=m and z&m==z for m in shared)]
    return dict(demands=required,adaptive=sums,static=stable,maximal=maximal)

def code(dst):
    cases=defaultdict(list)
    for line,r in zip(gzip.decompress((dst/'sky.gz').read_bytes()).decode().splitlines(),
                      csv.DictReader((dst/'twins.csv').open()),strict=True):
        h,q,k,visits,*v=line.split()
        masks=[int(z.split('=')[1]) for z in v]
        cover=union(masks)
        assert cover==int(r['tall_mask'])==int(r['oracle_mask'])
        assert points(cover)==int(r['tall'])
        assert max([points(b) for b in masks]+[0])==int(r['short'])
        assert int(r['short_mask']) in (masks or [0])
        scale=F(weight(h[-1])*43520,16*20*(18-weight(h[-1])))
        assert scale in (8,17)
        cases[int(k)].append((int(scale),masks))
    z={k:best_codes(cases[k]) for k in sorted(cases)}
    (dst/'coding.json').write_text(json.dumps(z,indent=2)+'\n')
    print(z[6])

if __name__=='__main__':
    build,out=map(Path,sys.argv[1:])
    tables(build,out)
    code(out)
