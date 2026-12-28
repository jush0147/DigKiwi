"""Exact Pareto frontiers via the two-action reduction; with separate comparisons to packed lexicographic scores."""
from game import *
from collections import defaultdict
from fractions import Fraction as Q

def prune(ps):
    best=-1
    keep=[]
    for a,b in sorted(set(ps),reverse=True):
        if b>best:keep.append((a,b))
        best=max(best,b)
    return keep

def plus(x,y):
    return prune((a+c,b+d) for a,b in x for c,d in y)

def unsupported(points):
    ans=[]
    for a,b in points:
        # Is there a ratio t >= 0 maximizing a*t+b?
        lo=max([Q(0)]+[Q(d-b,a-c) for c,d in points if c<a])
        hi=min([Q(d-b,a-c) for c,d in points if c>a],default=lo)
        if hi<lo:ans.append((a,b))
    return ans

def main():
    expect=defaultdict(dict)
    for line in open('target/triples'):
        i,k,a,b,ab,ba,o=map(int,line.split())
        expect[i][k]=((a,ab),(ba,b))
    ct=Counter()
    with open('target/frontiers','w') as out:
        for i,c,s,l,_,_ in roots():
            if not l:continue
            g=Game(c,s,l)
            stages=[]
            # At fixed AB and revealed UV, the best for both goals is simultaneously attainable.
            for val in (g.s,g.l):
                v=g.stages(val)[2]
                stages.append(np.add.reduceat(v,g.successor[1],axis=1,dtype=np.int32))
            best=np.maximum.reduceat(stages[0],g.pred[1],axis=0).sum(axis=1)
            other=np.maximum.reduceat(stages[1],g.pred[1],axis=0).sum(axis=1)
            for k,pair in expect[i].items():
                (a,ab),(ba,b)=pair
                ct['triples']+=1
                # A first with no positive short value can never improve on a positive long policy.
                allpoints=[]
                common=[]
                for ia,(left,right) in enumerate(zip(g.pred[1],list(g.pred[1][1:])+[len(stages[0])])):
                    if not best[ia,k]:continue
                    pts=[(0,0)]
                    for u in range(stages[0].shape[1]):
                        opts=prune(zip(*[v[left:right,u,k].tolist() for v in stages]))
                        pts=plus(pts,opts)
                    allpoints.extend(pts)
                    if best[ia,k]==a and other[ia,k]==b:
                        common.append(int(g.starts[0][ia]))
                pts=prune(allpoints)
                assert pts[0]==pair[0] and pts[-1]==pair[1]
                if len(pts)==1:continue
                missing=unsupported(pts)
                ct['same_A' if common else 'different_A']+=1
                ct['front size '+str(len(pts))]+=1
                ct['unsupported inputs']+=bool(missing)
                ct['unsupported points']+=len(missing)
                ct['zero if short first']+=ab==0
                ct['perfect short, zero long if short first']+=a==g.m and ab==0
                print(json.dumps([i,k,g.m,pts,common,missing],separators=(',',':')),file=out)
    print(sorted(ct.items()))
if __name__=='__main__':main()
