"""Static exact-cover relaxation on the compulsory ordinary rows."""
from functools import cache
from itertools import combinations
from pathlib import Path
import json,sys

def poses():
    rules=json.loads((Path(__file__).resolve().parents[2]/'support/guideline.json').read_bytes())
    result=set()
    for entry in rules['minos'].values():
        cells=entry['coords']
        for _ in range(4):
            bottom=min(y for y,x in cells)
            left=min(x for y,x in cells)
            q=tuple(sum(1<<(x-left) for y,x in cells if y==j)for j in range(bottom,max(y for y,x in cells)+1))
            result.add(q)
            cells=[(x,-y)for y,x in cells]
    assert len(result)==19
    return result

@cache
def templates(n,width):
    # Each lower slice has to fit into an original row. Permit spilling
    # the remaining upper slices outside the prefix even near a side wall.
    out=set()
    for shape in poses():
        for k in range(1,min(n,len(shape))+1):
            for ix in combinations(range(n),k):
                for shift in range(width-max(shape[:k]).bit_length()+1):
                    out.add(sum(shape[j]<<(shift+width*i) for j,i in enumerate(ix)))
    return sorted(out,key=lambda x:(-x.bit_count(),x))

@cache
def cover(gaps,width):
    n=len(gaps)
    full=sum(v<<(i*width)for i,v in enumerate(gaps))
    placements=[x for x in templates(n,width)if x&full==x]
    choices=[[]for _ in range(n*width)]
    for x in placements:
        bits=x
        while bits:
            b=bits&-bits
            bits-=b
            choices[b.bit_length()-1].append(x)
    failed={}
    def feasible(bits,left):
        if not bits:return True
        if failed.get(bits,-1)>=left:return False
        minimum=bits.bit_count()-4*(left-1)
        rest=bits
        branch=None
        while rest:
            b=rest&-rest
            rest-=b
            row=[]
            for q in choices[b.bit_length()-1]:
                if q.bit_count()<minimum:break
                if q&bits==q:row.append(q)
                if branch is not None and len(row)>=len(branch):break
            if branch is None or len(row)<len(branch):branch=row
            if not row:break
        if any(feasible(bits^x,left-1)for x in branch):return True
        failed[bits]=left
        return False
    lb=max((full.bit_count()+3)//4,max((x&~(x<<1)).bit_count()for x in gaps))
    for cost in range(lb,full.bit_count()+1):
        if feasible(full,cost):return cost
    raise AssertionError('vertical I can cover any individual cell in this relaxation')

def bounds(rows):
    # Return the gap count, then cumulative lower bounds on preparatory locks.
    gaps=[1023^r for r in rows]
    n=sum(x.bit_count()for x in gaps)
    a=(n+3)//4
    b=c=d=0
    usable=0
    for x in gaps:usable|=x
    assert usable<1023
    while usable:
        lo=(usable&-usable).bit_length()-1
        w=0
        while (usable>>(lo+w))&1:w+=1
        mask=((1<<w)-1)<<lo
        strip=tuple((x&mask)>>lo for x in gaps)
        count=(sum(x.bit_count()for x in strip)+3)//4
        b+=count
        c+=max(count,max((x&~(x<<1)).bit_count()for x in strip))
        d+=cover(strip,w)
        usable^=mask
    assert a<=b<=c<=d
    return [n,a,b,c,d]

def analyze(folder):
    data=json.loads((folder/'barriers.json').read_bytes())
    by={}
    for k,v in data.items():
        by[k]=bounds(list(map(int,k.split('/')))if k else [])
        if len(v)==4:assert by[k][-1]<=v[3]
    summary={}
    for j,name in enumerate(['roots','qualified','historical']):
        def total(f):
            return sum(f(by[k])*v[j]for k,v in data.items())
        summary[name]=dict(n=total(lambda y:1),blocked=total(lambda y:y[0]>0),
                           sum=[total(lambda y:y[i])for i in range(1,5)],
                           betterThanArea=[total(lambda y:y[i]>y[1])for i in range(1,5)],
                           betterThanPrior=[total(lambda y:y[i]>y[i-1])for i in range(2,5)],
                           byFourImpossible=[total(lambda y:y[i]>3)for i in range(1,5)])
    return dict(summary=summary,byPrefix=by)

if __name__=='__main__':
    print(json.dumps(analyze(Path(sys.argv[1]))))
