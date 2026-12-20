"""Finite exact masses and a second, source-first check of selected prefixes."""
import argparse
from collections import Counter
from functools import lru_cache
import gzip
import itertools
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
minos=json.loads((HERE.parents[1]/'support/guideline.json').read_bytes())['minos']
bags=[''.join(s) for s in itertools.permutations('IJLOSTZ') if ''.join(s[:2]) not in ('SZ','ZS')]
assert len(bags)==4800


def templates():
    forms=set()
    for p,record in minos.items():
        cells=record['coords']
        for _ in range(4):
            cells=[(-x,y) for y,x in cells]
            y0,x0=map(min,zip(*cells))
            for x in range(10-max(j-x0 for i,j in cells)):
                g=[j-x0+x for i,j in cells if i==y0]
                if len(g)==1:
                    m=sum(1<<(10*(i-y0-1)+j-x0+x) for i,j in cells if i>y0)
                    forms.add((p,g[0],m))
    return forms


def check(z,forms):
    # Independent direction. Start at each bag, branch on Hold, verify
    # feasibility by explicit ordinary rows. The hole order stays fixed.
    @lru_cache(None)
    def play(cap,h,p,tail):
        if h==5:
            return True
        b=cap+(0,)*5
        for piece,held in ((p,tail[0]),(tail[0],p)):
            moves=[]
            if piece=='O':
                for col in range(9):
                    bit=3<<col
                    for y in range(len(cap)+1):
                        if not y or b[y-1]&bit:
                            moves.append((0,)*y+(bit,bit))
            else:
                moves=lookup[piece,z[h]]
            for m in moves:
                q=list(b)
                if any(q[j]&mask for j,mask in enumerate(m)):
                    continue
                for j,v in enumerate(m):
                    q[j]|=v
                q=[v for v in q if v!=1023]
                while q and q[-1]==0:
                    q.pop()
                if play(tuple(q),h+(piece!='O'),held,tail[1:]):
                    return True
        return False
    lookup={(p,x):[] for p in minos for x in range(10)}
    for p,x,m in forms:
        lookup[p,x].append(tuple((m>>(10*i))&1023 for i in range(3)))
    return ''.join('1' if play((),0,s[0],s[1:]) else '0' for s in reversed(bags))


def run(folder,binary):
    raw=subprocess.check_output([sys.executable,HERE/'emit.py'])
    forms=templates()
    assert forms=={(p,int(x),int(m)) for p,x,m in map(str.split,raw.decode().splitlines())}
    file=folder/'five.txt.gz'
    if binary:
        file.write_bytes(gzip.compress(subprocess.check_output([binary],input=raw),mtime=0))
    data={}
    for row in gzip.decompress(file.read_bytes()).decode().splitlines():
        k,n,*audit=row.split()
        k=k.zfill(5)
        assert k not in data and 0<int(n)<=4800
        data[k]=(int(n),audit)
    m=can=joint=tests=n=0
    hist=Counter()
    for z in itertools.product(range(10),repeat=5):
        if any(x==y for x,y in zip(z,z[1:])):
            continue
        k=''.join(map(str,z))
        count,audit=data.get(k,(0,[]))
        if int(k)%997==0:
            expected=check(z,forms)
            assert expected.count('1')==count
            assert audit==([expected] if count else [])
            tests+=1
        w=1 if z[0] in (0,9) else 2
        for x,y in zip(z,z[1:]):
            w*=(16 if x in (0,9) else 17)*(1 if y in (0,9) else 2)
        n+=1
        m+=w
        joint+=w*count
        can+=w*(count>0)
        hist[count]+=1
    assert m==18*272**4 and n==10*9**4 and n-hist[0]==len(data)
    ans=dict(orders=len(bags),holes=n,feasible_holes=len(data),checked=tests,
             template_count=len(forms),no_source_choice=hist[0],valid_pairs=n*len(bags),
             feasible_pairs=sum(k*v for k,v in hist.items()),max_bags=max(hist),
             possible_mass=can,den=m,weighted_pairs=joint,joint_den=m*4800,
             free_bag=can/m,random_bag=joint/(m*4800),
             with_last_bag=joint*3/(m*4800*7))
    (folder/'five.json').write_text(json.dumps(ans,indent=2)+'\n')
    print(ans)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    run(**vars(p.parse_args()))
