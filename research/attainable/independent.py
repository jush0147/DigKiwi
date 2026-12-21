"""Second check of the supported-placement region on selected examples."""
import sys,subprocess,json
from itertools import permutations,product
from pathlib import Path
from data import panel,packet,PIECES,forms,encode
from reference import FORMS
from analyze import read

def wordlist(bag):
    return [''.join(s) for s in permutations(bag)]

def matrices():
    # Only the names used to compare move prefixes come from the main solver.
    names={(PIECES[p],x,m):f'{p},{r},{x}' for p,r,x,h,m in forms()}
    for p in PIECES:
        for x,rows,_ in FORMS[p]:
            key = p,x,sum(r<<(10*i) for i,r in enumerate(rows))
            yield p,names.pop(key),len(rows),*rows
    assert not names

def generate(binary,o):
    cfg=packet(o)
    words=wordlist(cfg[2])
    buf=encode([*matrices(),cfg,words])
    result=subprocess.check_output([binary],input=buf,text=True)
    values={}
    for row in result.splitlines():
        a,b,c,*m=row.split()
        assert (a,b,c) not in values
        values[a,b,c]=tuple(map(int,m))
    return words,values

def frontier(words,masks):
    # Fix a word first, then forget hidden information in reverse time.
    values={}
    for key,(a,b,both) in masks.items():
        for j,w in enumerate(words):
            if both>>j&1:
                choices={(1,1)}
            else:
                choices={(int(a>>j&1),0),(0,int(b>>j&1))}
            values[w,key]=choices
    def pareto(v):
        return {a for a in v if not any(x>=a[0] and y>=a[1] and a!=(x,y) for x,y in v)}
    for length in (2,1,0):
        sums={}
        for (s,m),v in values.items():
            key=s[:length],m
            sums[key]=pareto({(a+c,b+d) for (a,b),(c,d) in product(sums.get(key,{(0,0)}),v)})
        tmp={}
        for (s,m),v in sums.items():tmp.setdefault((s,m[:-1]),set()).update(v)
        values={k:pareto(v) for k,v in tmp.items()}
    return sorted(values['',()],reverse=True)

if __name__=='__main__':
    binary,folder=sys.argv[1],Path(sys.argv[2])
    obs=panel()
    outer=read(folder/'outer.txt')
    for k in [(4,17),(5,94),(27,73)]:
        words,masks=generate(binary,obs[k])
        r=outer[k]
        got=frontier(words,masks)
        assert got==r.points
        comb=[0,0,0]
        for v in masks.values():
            for i,a in enumerate(v):comb[i]|=a
        assert comb==[r.a,r.b,r.both]
        name='matrix-%03d-%d.txt'%k
        (folder/name).write_text(encode([(*key,*v) for key,v in sorted(masks.items())]))
        print(k,len(masks),got,flush=True)
