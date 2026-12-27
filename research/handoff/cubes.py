"""Smallest coordinate proof of one fixed legal trace above a projected floor."""
from roots import *
from functools import lru_cache
from statistics import median
M=1023
shapes=json.load(open('../../support/guideline.json'))['minos']
extra=[(1,0),(0,1),(-1,0),(0,-1)]

@lru_cache(None)
def offsets(p,d):
    s=shapes[p]
    a=s['coords']
    for _ in range(d):a=[(s['width']-1-j,i) for i,j in a]
    return a

def walk(z,path):
    # Each row stores its current occupancy, its initial index (-1 for a
    # new row), and bits fixed by later writes. No unknown slides sideways.
    board=[(v,i,0) for i,v in enumerate(z['b'])]
    h=z['hold'];g=len(z['holes'])
    d=0
    clauses=set()
    trace=[]
    def check(y,x,r):
        hits=need=0
        for i,j in offsets(p,r):
            u,v=y+i,x+j
            if u<0 or not 0<=v<10 or u==0 and v!=hole:return False
            if not 1<=u<=9:continue
            row,idx,add=board[u-1]
            if add>>v&1:return False
            if idx<0:continue
            bit=1<<(idx*10+v)
            if row>>v&1:hits|=bit
            else:need|=bit
        if hits:
            clauses.add(hits)
            return False
        while need:
            bit=need&-need
            clauses.add(bit)
            need^=bit
        return True
    for c,keys in zip(z['tape'],path):
        hole=int(z['holes'][d])
        if keys.startswith('H'):p,h=h,c;keys=keys[1:]
        else:p=c
        s=shapes[p]
        y,x=s['spawn'];y+=1-g;r=0
        assert check(y,x,r)
        assert keys[-1]=='!'
        for key in keys:
            if key in 'lr':
                x+=1 if key=='r' else -1
                assert check(y,x,r)
            elif key in 'v!':
                while check(y-1,x,r):y-=1
            else:
                e=(r+{'<':-1,'>':1,'2':2}[key])%4
                tests=[(0,0)] if p=='O' else ([(0,0),extra[r]] if key=='2' else s['kicks'][key+str(e)])
                for dy,dx in tests:
                    if check(y+dy,x+dx,e):
                        y,x,r=y+dy,x+dx,e
                        break
                else:raise AssertionError()
            trace.append((key,y,x,r))
        dig=0
        for i,j in offsets(p,r):
            u,v=y+i,x+j
            if not u:dig+=1;continue
            assert 1<=u<=9
            b,idx,add=board[u-1]
            board[u-1]=b|1<<v,idx,add|1<<v
        assert dig<=1
        trace.append(tuple(i for i,(v,_,_) in enumerate(board) if v==M))
        for v,idx,add in board:
            if idx<0:continue
            if v==M:
                for j in range(10):
                    if not add>>j&1:clauses.add(1<<(idx*10+j))
            else:clauses.add((v^M)<<(idx*10))
        board=[x for x in board if x[0]!=M]
        cleared=9-len(board)
        board.extend([(0,-1,0)]*cleared)
        d+=dig
        g=min(z['left']-d,max(g-1,3) if dig else g if cleared else 9)
    assert d==z['goal'] or not path
    return clauses,trace

def minimal(clauses,fixed):
    rows=sorted({m for m in clauses if not m&fixed},key=lambda v:(v.bit_count(),v))
    keep=[]
    for m in rows:
        assert m
        if all(q&m!=q for q in keep):keep.append(m)
    @lru_cache(None)
    def search(S):
        if not S:return 0
        mask=S[0];best=None
        while mask:
            bit=mask&-mask
            v=bit | search(tuple(m for m in S if not m&bit))
            if best is None or v.bit_count()<best.bit_count():best=v
            mask^=bit
        return best
    ans=fixed|search(tuple(keep))
    assert all(ans&m for m in clauses)
    return ans

def bits(rows):return sum(v<<(10*i) for i,v in enumerate(rows))
def unpack(v):return [(v>>(10*i))&M for i in range(9)]
def low(h):return (1<<(10*h))-1
def proofs(z,res):
    f,a,path,_,_=res
    assert (a==3 and not path) or (a<3 and len(path)==z['goal']+a)
    clauses,trace=walk(z,path)
    for i,v in enumerate(z['b']):clauses.add((M^v)<<(10*i))
    # Entire cube consists of nonfull rows. No promise of reachability.
    level=next((j for j,c in zip([0,1,2,3,4,5,6,9],f) if c==a),9)
    b=bits(z['b'])
    fixed=minimal(clauses,low(level))
    h=height(z['b'])
    onpile=minimal(clauses,low(level)|(low(9)^low(h)))
    for x in fixed,onpile:
        for value in [b&x,b|low(9)^x]:
            other=dict(z,b=unpack(value))
            assert M not in other['b']
            assert walk(other,path)[1]==trace
    # fixed, selected ones, height-conditioned fixed
    return [level,hex(fixed),hex(b&fixed),hex(onpile)]
def read(name):return map(json.loads,open('target/'+name))
def run_all():
    hist=collections.Counter()
    sums=collections.defaultdict(list)
    examples=[]
    with open('target/cubes','w') as out:
        for i,(z,r) in enumerate(zip(read('roots'),read('curve'),strict=True)):
            f,a,path,_,_=r
            proof=proofs(z,r)
            dump(out,proof)
            k,m,_,mh=proof
            h=height(z['b'])
            free=90-int(m,16).bit_count()
            saved=90-int(mh,16).bit_count()
            hist[h,k]+=1
            if saved:examples.append((saved,i,h,k,a))
            for key in [a,'all']:
                sums[key].append([free,saved,10*h])
    for key in [0,1,2,3,'all']:
        cols=list(zip(*sums[key]))
        print(key,len(cols[0]),'free in 90, free with H, raw in H',
              [(sum(l),sum(x>0 for x in l),median(l),max(l)) for l in cols])
    print('conditional examples',sorted(examples,reverse=True)[:8])
if __name__=='__main__':run_all()
