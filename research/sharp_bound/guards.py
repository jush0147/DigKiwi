"""Compare full and O-only guarantees per first move on the old #183 tables."""
from collections import defaultdict, Counter
from itertools import zip_longest
import lzma
import json
import sys

sys.path.insert(0,'../second_hole')
from score import P,X,domain,solve

O = P.index('O')
Y = (1<<10)-1
A = 1<<10


def guarantee(a,z,reduced):
    # End of table: choose the last retained action AFTER seeing W, BEFORE seeing z.
    # A flag is X. Bits 0..9 are Y for the ten different second holes.
    m = len(a['holes'])-2
    last, expand, n = domain(a['q'],m)
    nodes = defaultdict(int)
    for hs,rows in z['table']:
        hit = defaultdict(lambda:[0]*n)
        for tag,mask in rows:
            for pre,poss in expand[tuple(tag[1:])]:
                for j in poss:
                    if reduced and O not in pre[1:] and last[pre][j]!=O:
                        continue
                    hit[tag[0],pre][j] |= mask
        for (x,pre),values in hit.items():
            allowed = last[pre]
            if reduced and O in allowed:
                values = [values[allowed.index(O)]]
            assert all(v&X for v in values)
            y = Y
            for v in values:
                y &= v
            nodes[tuple(hs[:-1]),x,pre] |= y | A
    # Alternate intersection across draws with union across actions.
    guards = {}
    while nodes:
        children = defaultdict(dict)
        for (hs,x,pre),mask in nodes.items():
            children[hs,x,pre[:-1]][pre[-1]] = mask
        nodes = defaultdict(int)
        guards = {}
        for (hs,x,pre),options in children.items():
            y = Y
            all_x = True
            for p in set(range(7))-set(pre[1:]):
                v = options.get(p,0)
                y &= v
                # Only at the last letter of W can the X test skip non-O.
                if not (reduced and len(pre)==m-1 and O not in pre[1:] and p!=O):
                    all_x &= bool(v&A)
            v = y | (A if all_x else 0)
            assert not y or all_x
            if not v:
                continue
            if len(hs)==1:
                guards[hs[0],x] = v
            else:
                nodes[hs[:-1],x,pre] |= v
    return guards


def main():
    counts = {4:Counter(),5:Counter()}
    with open('target/roots') as src,lzma.open('../second_hole/hits.xz') as inp:
        for i,(line,raw) in enumerate(zip_longest(src,inp)):
            a=json.loads(line)
            g=len(a['holes'])
            if g not in counts or len(a['q'])!=1:
                continue
            z=json.loads(raw)
            full=guarantee(a,z,False)
            short=guarantee(a,z,True)
            assert full==short, i
            n=42 if g==4 else 210
            total=defaultdict(int)
            for (b,x),v in full.items():
                total[x]|=v
            ref={(x,y):(u,v) for x,y,_,u,v,*_ in solve(a,z,True)}
            tests=0
            for x in range(10):
                if x==int(a['holes'][-1]):
                    continue
                for y in range(10):
                    if x==y:
                        continue
                    u,v=ref.get((x,y),(0,0))
                    assert bool(total[x]&A)==(u==n)
                    assert bool((total[x]>>y)&1)==(v==n)
                    tests+=1
            counts[g].update(roots=1,conditions=tests,guard_b_x=len(full),
                             guard_b_x_y=sum((v&Y).bit_count() for v in full.values()))
            print(i,g,len(full),sum((v&Y).bit_count() for v in full.values()))
    for g,v in counts.items():
        print('g',g,dict(v))


if __name__=='__main__':
    main()
