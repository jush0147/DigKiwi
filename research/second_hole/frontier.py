"""Keep all deterministic Pareto choices in every conflicting information set.
Explicit child draws, independent of the packed lexicographic evaluation.
"""
from collections import defaultdict, Counter
from fractions import Fraction as F
from itertools import zip_longest
import sys, json, csv
from score import solve, readlines
P='IJLOSTZ'

def tails(qs,m):
    def rec(pre,available):
        if len(pre)==m+1:
            yield pre
            return
        if not available:available=P
        for p in available:
            yield from rec(pre+p,available.replace(p,''))
    return list(rec('',qs))

def prune(pairs):
    front=[]
    for v in sorted(set(pairs),reverse=True):
        if not front or v[1]>front[-1][1]:front.append(v)
    return front

def combine(sets):
    left=[(0,0)]
    for right in sets:
        left=prune((x+u,y+v) for x,y in left for u,v in right)
    return left

def pareto(a,z,targets):
    m=len(a['holes'])-2
    letters=tails(a['q'],m)
    expands=defaultdict(list)
    for t in letters:
        for j in range(len(t)+1):
            expands[tuple([P.index(c) for c in t[:j]]+[7]*(4-j))].append(t)
    need=defaultdict(set)
    for x,y,q in targets:need[x,q].add(y)
    # For each fixed prefix of actions, a given draw can reach level 0,1 or 2.
    level=defaultdict(dict)
    for hs,rows in z['table']:
        b=tuple(hs)
        for (x,*tag),mask in rows:
            for t in expands[tuple(tag)]:
                for y in need.get((x,t[0]),()):
                    key=(x,y,b,t[:-1])
                    value=level[key]
                    score=1 if mask==(1<<20) else 2 if mask&(1<<y) else 0
                    if score:value[t[-1]]=max(value.get(t[-1],0),score)
    choices=defaultdict(list)
    for (x,y,b,t),r in level.items():
        if not r:continue
        choices[x,y,b[:-1],t].append((len(r),sum(v==2 for v in r.values())))
    for j in range(m-1,0,-1):
        chance=defaultdict(list)
        for (x,y,b,t),points in choices.items():
            chance[x,y,b,t[:-1]].append(prune(points))
        choices=defaultdict(list)
        for (x,y,b,t),children in chance.items():
            choices[x,y,b[:-1],t].extend(combine(children))
    for x,y,q in targets:
        yield (x,y,q),prune(choices[x,y,(),q]) or [(0,0)]

def nonsupported(front):
    # Test against all chords, using integers only.
    return [p for j,p in enumerate(front)
            if any((p[1]-a[1])*(a[0]-b[0]) < (b[1]-a[1])*(a[0]-p[0])
                   for a in front[:j] for b in front[j+1:])]

def analyze(src,table,points,output):
    sizes=Counter();nonsup=Counter();gapmax=Counter()
    refs=list(csv.DictReader(open(points)))
    count=0;strong=[]
    with open(output,'w') as f:
        for i,(a,z,r) in enumerate(zip_longest(readlines(src),readlines(table),refs)):
            if not int(r['gap']):continue
            cells=solve(a,z,True)
            conflicts={tuple(c[:3]):c[3:] for c in cells if c[4]>c[5]}
            den=Counter(t[0] for t in tails(a['q'],len(a['holes'])-2))
            for k,front in pareto(a,z,conflicts):
                x,y,q=k
                X,Y,YX,XY,_,both=conflicts[k]
                assert front[0]==(X,YX) and front[-1]==(XY,Y)
                assert max(sum(p) for p in front)==both
                best=max(F(v-YX,X-u) for u,v in front[1:])
                n=den[q]
                size=len(front)
                missed=nonsupported(front)
                sizes[size]+=1
                nonsup[len(missed)]+=1
                gapmax[a['id']]+=1
                count+=1
                strong.append((best,(i,x,y,q),front))
                print(json.dumps([i,x,y,q,n,front,missed],separators=(',',':')),file=f)
    print('conflicts',count,'front sizes',sorted(sizes.items()),'unsupported',sorted(nonsup.items()))
    print('largest thresholds',sorted(strong,reverse=True)[:6])

if __name__=='__main__':analyze(*sys.argv[1:])
