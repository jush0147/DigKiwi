"""Ninety messages, incompatible even when all usable pieces are deducible."""
from find import *
from score import P,X
from witness import replay
import itertools
from collections import defaultdict

def separate(data):
    pool=direct()
    need=target
    while need:
        tmp,todo=need,[]
        for _ in range(12):
            i=max(pool,key=lambda k:(pool[k]&tmp).bit_count())
            if not pool[i]&tmp:
                break
            tmp &= ~pool.pop(i)
            todo.append(i)
        assert todo
        for i in todo:
            a=data[i]
            lower,upper=[score(a,m) for m in ['drop','free']]
            covered=pairs(masks(lower))&pairs(masks(upper))
            if need&covered:
                need &= ~covered
                print(i,*a[:3])


def instance(w,h,a):
    return dict(a,holes=h,tape=a['tape'][:2]+w[:5],q=''.join(sorted(w[5:])))


def chosen():
    roots=list(map(json.loads,open('target/roots')))
    for line in open('pairs.txt'):
        i,j,w,h=line.split()
        a=roots[int(j)]
        assert len(a['q'])==2 and len(a['holes'])==3 and a['holes'][0]==h[0]
        assert sorted(w)==list(P) and h[0]!=h[1] and h[1]!=h[2]
        yield int(i),int(j),w,h,a


def witnesses(i,w,h,a):
    v=instance(w,h,a)
    p=subprocess.run(['target/release/second-hole','drop','2','trace'],
                     input=json.dumps(v),capture_output=True,text=True,check=True)
    paths={}
    for line in p.stderr.splitlines():
        (x,*tag),mask,path=json.loads(line)
        if mask==X:continue
        if not w[5:].startswith(''.join(P[t] for t in tag if t!=7)):continue
        for y in range(10):
            if mask>>y&1:
                paths.setdefault(10*x+y,dict(v,idx=i,x=x,y=y,policy='drop',goal=2,path=path,tail=w[5:]))
    return paths


def verify():
    missing=target
    edges={}
    all_paths=[]
    with open('target/upper','w')as out:
        for i,j,w,h,a in chosen():
            upper=score((j,w,h,a),'free')
            paths=witnesses(i,w,h,a)
            all_paths.extend(paths.values())
            avail=sum(1<<j for j in paths)
            supports=masks(upper)
            assert avail & ~reduce(or_,supports,0)==0
            if i==950:
                # Same first four holes, opposite Hold choices forced by the fifth.
                assert (w,h,a['carry'])==('LIOSZTJ','128','I')
                for xy,required in [(1,'I'),(2,'L')]:
                    holds=[chr((int(b,16)>>90)&127) for b,s in table(upper).items() if xy in s]
                    assert xy in paths and holds==[required]
                    assert all(int(b,16)>>97==1 for b,s in table(upper).items() if xy in s)
            safe=pairs([avail&v for v in supports])
            assert safe&missing
            for j,k in show(safe&missing):
                edges[k,j]=i
            missing&=~safe
            print(json.dumps([i,sorted(paths),{b:sorted(s) for b,s in table(upper).items()}],
                             separators=(',',':')),file=out)
    assert not missing and len(edges)==4005
    with open('target/edges','w')as out:
        for (a,b),i in sorted(edges.items()):print(f'{a:02} {b:02} {i}',file=out)
    print('separations',len(edges),'cases',len(set(edges.values())))
    replay(all_paths)


if __name__=='__main__':
    if len(sys.argv)>1:
        separate(list(cases(80000)))
    else:
        verify()
