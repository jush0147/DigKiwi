"""Lock-by-lock reference for the clipped relaxation on nonempty caps."""
import random,sys,subprocess
from pathlib import Path
from functools import lru_cache
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'stream_cost'))
from oracle import pieces,slots,forms,erase

def slow(h,q,rows,budget):
    @lru_cache(None)
    def walk(t,d,r,a,b,c):
        if d==len(h):return True
        if t+len(h)-d>budget:return False
        for incoming in q[t+1] if t+1<len(q) else pieces:
            for p,m in {(r,incoming),(incoming,r)}:
                if walk(t+1,d,m,a,b+4,c+slots[p]):return True
                for cost,need,kept in erase(a):
                    if cost>b or need>c:continue
                    for f in forms[p,int(h[d])]:
                        if any(x&y for x,y in zip(kept,f)):continue
                        dest=tuple(x|y for x,y in zip(kept,f)if x|y)+kept[3:]
                        if walk(t+1,d+1,m,dest,b-cost,c-need):return True
        return False
    return walk(0,0,q[0],rows,0,0)

def cases():
    rng=random.Random(126123)
    for i in range(490):
        yield str(i%10),pieces[i//10%7]+pieces[i//70],()
    for i in range(550):
        n=i%4+1
        a=tuple(rng.randrange(1,1023) for j in range(rng.randrange(1,6)))
        q=''.join(rng.choices(pieces,k=rng.randint(2,8)))
        x,y=rng.sample(range(10),2)
        h=(str(x)+str(y))*2 if i%3==0 else ''.join(map(str,rng.choices(range(10),k=4)))
        yield h[:n],q,a
    for i in range(60):
        yield '012343',''.join(rng.choices(pieces,k=8)),(1<<(i%10),)

if __name__=='__main__':
    tests=list(cases())
    data=''.join(' '.join(map(str,[h,q,len(a),*a]))+'\n'for h,q,a in tests)
    lines=subprocess.check_output([sys.argv[1]],input=data,text=True).splitlines()
    checks=exact=0
    for (h,q,a),line in zip(tests,lines,strict=True):
        val=int(line.split()[0])
        assert len(h)<=val<=len(h)+5
        limit=len(h)+(4 if len(h)<=2 else 2)
        for t in sorted(set([min(val-1,limit),min(val,limit)])):
            assert slow(h,q,a,t)==(val<=t),(h,q,a,t,val)
            checks+=1
        exact+=int(val<=limit or limit==len(h)+4)
    print(f'{len(tests)} cases, {checks} deadlines, {exact} fully determined clipped values')
