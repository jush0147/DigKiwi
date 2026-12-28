"""Public roots, post-dig boards, and bounded synthetic configurations."""
import json,lzma,random
P='IJLOSTZ'
def read(name):
    with lzma.open('../moving_seam/evidence/'+name+'.xz') as f:
        yield from map(json.loads,f)
def trim(b):
    while b and not b[-1]:b.pop()
    return b
def cases():
    for i,x in enumerate(read("input")):
        yield ['R',i],trim(x['b']),x['g']
    for i,t in enumerate(read("input.graph")):
        # First and last positive tail entry with no P left in the original task.
        a=[(j,state) for j,(state,e,tags) in enumerate(t[2]) if tags and state[0]-state[1]==2]
        if a:
            for j,(n,d,b,h,g) in (a[:1]+(a[-1:] if len(a)>1 else [])):
                yield ['F',i,j],trim(b),g
    for m in range(1023):
        yield ['S',m],trim([m]),9
    for i in range(10):
        for j in range(10):
            yield ['D',i,j],[1<<i,1<<j],3
    rng=random.Random(17061)
    for k in range(600):
        b=[]
        for t in range(2+k%9):
            a,c=rng.randrange(1023),rng.randrange(1023)
            v=[a&c,a,(a|c)%1023,a&c&rng.randrange(1023)][k%4]
            b.append(v)
        yield ['A',k],trim(b),9
def dump(f,x):print(json.dumps(x,separators=(',',':')),file=f)
if __name__=='__main__':
    with open('target/cases','w') as c,open('target/input','w') as out:
        for tag,b,g in cases():
            dump(c,[tag,b,g])
            for p in P:dump(out,[b,g,p])
