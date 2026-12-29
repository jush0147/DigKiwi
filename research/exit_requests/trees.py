"""A trie of old physical histories. The only hidden inputs are a draw word and R,S."""
from collections import Counter, defaultdict
from itertools import combinations
import json, sys
sys.path.insert(0,'../one_spare')
from score import draws

def rows(two=False):
    data=list(map(json.loads,open('target/input')))
    for j,(tag,calls,n,rec) in enumerate(map(json.loads,open('target/extra_raw' if two else 'target/rows'))):
        i=tag if two else j
        case=data[i]
        if not two:assert case[0]==tag
        assert n==len(rec)
        yield i,case,calls,rec

def code(a):
    p,d,b,g,h=a
    return (p,d,tuple(b),g,h)

def key(row):
    return (len(row),*row[-1][2:])

def patterns(case):
    letters=draws(case[4],len(case[1])-3)
    w=len(letters[0])
    return [n for n in range(w) if len({v[:n+1] for v in letters})>len({v[:n] for v in letters})]+[w]

class Node:
    def __init__(self,n,w,h):
        self.n=n
        self.w=w
        self.h=h
        self.actions={}
        self.ends=set()
        self.routes=[]
    def at(self):
        yield self
        for v in self.actions.values():yield from v.at()

class Tree:
    def __init__(self,case,rec):
        g=len(case[1])
        self.case=case
        self.words=draws(case[4],g-3)
        self.ws=patterns(case)
        self.exits={}
        self.labels=[]
        self.ids=defaultdict(list)
        self.hist=[]
        self.pay=[]
        self.root=Node(0,0,0)
        self.leaf=[]
        for j,(path,m) in enumerate(rec):
            path=tuple(map(code,path))
            self.hist.append(path)
            e=self.exits.setdefault(key(path),len(self.exits))
            if m:
                mask=tuple(int(a,16)|int(b,16)|int(c,16) for a,b,c in m)
                if e==len(self.pay):self.pay.append(mask)
                assert self.pay[e]==mask
            self.labels.append(e)
            self.ids[e].append(j)
            u=self.root
            d=0
            for t,a in enumerate(path,1):
                u.ends.add(e)
                u.routes.append(j)
                d+=int(a[1])
                h=min(2,d+a[3]-g)
                assert u.h<=h and d-int(a[1])<g
                if a not in u.actions:
                    u.actions[a]=Node(t,min(t,g-3),h)
                u=u.actions[a]
            assert u.h==2 and d==g and not u.routes
            u.ends.add(e)
            u.routes.append(j)
            self.leaf.append(u)

    def thresholds(self,i,j):
        a,b=self.hist[i],self.hist[j]
        node=self.root
        for l,r in zip(a,b):
            if l!=r:break
            node=node.actions[l]
        return node.w,node.h

    def joint(self,left,right):
        # For distinct exits: either threshold suffices, possibly reached by different route pairs.
        l=[self.thresholds(i,j) for i in left for j in right]
        return max(w for w,h in l),max(h for w,h in l)

    def possible(self,asks,route_ids=None):
        # A direct backtracking oracle for concrete lists of requests.
        def visit(u,req):
            if not {e for word,xy,e in req}<=u.ends:return False
            if not u.actions:return True
            for v in u.actions.values():
                if route_ids is not None and not any(i in route_ids for i in v.routes):continue
                blocks=defaultdict(list)
                for w,xy,e in req:blocks[w[:v.w],xy[:v.h]].append((w,xy,e))
                if all(visit(v,block) for block in blocks.values()):return True
            return False
        return visit(self.root,asks)

def certify(t,verbose=False):
    logs=[]
    for u in t.root.at():
        if len(u.routes)==len(u.ends):continue
        actions=list(u.actions.values())
        if len(actions)<2:continue
        ids=[set(a.routes) for a in actions]
        overlaps=0
        for a,b in combinations(range(len(actions)),2):
            common=actions[a].ends&actions[b].ends
            if not common:continue
            overlaps+=1
            for c in range(b+1,len(actions)):
                M=common|((actions[a].ends|actions[b].ends)&actions[c].ends)
                if not any(M<=v.ends for v in actions):
                    logs.append(('clique',u.routes[0],u.n,a,b,c))
            for e,f in combinations(sorted(common),2):
                i,j=set(t.ids[e]),set(t.ids[f])
                p=t.joint(i&ids[a],j&ids[a])
                q=t.joint(i&ids[b],j&ids[b])
                for w in t.ws:
                    for h in range(3):
                        if w<u.w or h<u.h:continue
                        if (w<p[0] or h<p[1])!=(w<q[0] or h<q[1]):
                            logs.append(('inherit',u.routes[0],u.n,e,f,w,h,p,q))
        if verbose and overlaps:print(u.routes[0],u.n,len(actions),overlaps)
    return logs
if __name__=='__main__':
    for i,case,c,rec in rows():
        if not rec:continue
        t=Tree(case,rec)
        if len(t.exits)<len(rec):print(i,certify(t,True)[:5])
