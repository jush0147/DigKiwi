"""Direct engine recomputation, including all 10 columns per queried group."""
import sys
from collections import defaultdict
from multiprocessing import Pool
sys.path.insert(0,'../contact_transfer')
from native import query, invoke
from study import static
from source import P

def rows(b):
    a=[]
    while b:
        a.append(b&1023)
        b>>=10
    return a

def pack(v):
    return sum(r<<(10*i) for i,r in enumerate(v))

def batch(a):
    n=0
    for (b,p,g,x,want),raw in zip(a,invoke("native",(query(rows(b),g,x,p,False)
                                    for b,p,g,x,_ in a)),strict=True):
        if p=='O':
            got={pack(v) for d,v in raw if pack(v).bit_count()==b.bit_count()+4}
            assert not any(d for d,v in raw)
        else:
            got={pack(v) for d,v in raw if d}
            assert got <= set(map(pack,static(rows(b),x,p)))
        assert got==want,(b,p,g,x,got,want)
        n+=len(got)
    return len(a),n

def items():
    place=defaultdict(set)
    start=dict(tuple(map(int,s.split())) for s in open('target/start'))
    for s in open('target/places'):
        b,m,v=map(int,s.split())
        assert start[b]==m
        place[b].add(v)
    for b in start:yield b,'O',3,0,place[b]
    yield from digqueries('query','legal')

def digqueries(query_file,table):
    for q,s in zip(open('target/'+query_file),open('target/'+table),strict=True):
        b,p,g,*z=map(int,s.split())
        assert [b,p,g]==list(map(int,q.split()))
        for x in range(10):
            yield b,P[p],g,x,{v for m,v in zip(z[::2],z[1::2],strict=True) if m>>x&1}

def chunks(stream):
    a=[]
    for u in stream:
        a.append(u)
        if len(a)==512:
            yield a
            a=[]
    if a:yield a
if __name__=='__main__':
    with Pool(3) as workers:
        data=digqueries('q3','third') if 'third' in sys.argv else items()
        ns,ms=zip(*workers.imap(batch,chunks(data)))
    print('Stacker queries',sum(ns),'distinct D or O zero results',sum(ms))
