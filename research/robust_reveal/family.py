"""Downward-closed families of jointly solvable demands. Empty demand is always feasible."""
import sys
from functools import cache
sys.setrecursionlimit(max(30000,sys.getrecursionlimit()))

class Family:
    def __init__(self,worlds,limit=1000000):
        self.worlds=worlds
        self.nodes=N=[(len(worlds),0,0),(len(worlds),0,0)]
        table={}
        def node(v,lo,hi):
            if not hi:return lo
            key=v,lo,hi
            z=table.get(key)
            if z is not None:return z
            assert v<min(N[lo][0],N[hi][0])
            if len(N)>=limit:raise OverflowError('diagram limit')
            z=table[key]=len(N)
            N.append(key)
            return z
        @cache
        def either(a,b):
            if a==b or b==1:return a
            if a==1:return b
            i,l,h=N[a]
            j,m,n=N[b]
            if i==j:return node(i,either(l,m),either(h,n))
            if i<j:return node(i,either(l,b),h)
            return node(j,either(a,m),n)
        @cache
        def product(a,b):
            if a==1:return b
            if b==1:return a
            i,l,h=N[a]
            j,m,n=N[b]
            assert i!=j
            if i<j:return node(i,product(l,b),product(h,b))
            return node(j,product(a,m),product(a,n))
        @cache
        def projection(a,mask):
            if a==1:return 1
            i,l,h=N[a]
            if not(mask>>worlds[i][2]&1):return projection(l,mask)
            return node(i,projection(l,mask),projection(h,mask))
        @cache
        def gap(a,b):
            # Minimum cardinality in A outside B, and one such set.
            if not a or a==b:return (len(worlds)+1,0)
            if not b:return (0,0)
            i,l,h=N[a]
            j,m,n=N[b]
            if i<j:return (1,1<<i)
            if i>j:return gap(a,m)
            x,y=gap(h,n)
            return min(gap(l,m),(x+1,y|(1<<i)))
        @cache
        def count(a):
            if a<2:return a
            _,l,h=N[a]
            return count(l)+count(h)
        @cache
        def size(a):
            if a==1:return 0
            _,l,h=N[a]
            return max(size(l),1+size(h))
        @cache
        def power(mask):
            if not mask:return 1
            v=(mask&-mask).bit_length()-1
            tail=power(mask&(mask-1))
            return node(v,tail,tail)
        self.either=either
        self.product=product
        self.gap=gap
        self.count=count
        self.size=size
        self.power=power
        self.table=table
        self.projection=projection
    def free(self):
        for f in [self.either,self.product,self.gap,self.count,self.size,self.power,self.projection]:
            f.cache_clear()
        self.table.clear()
    def pieces(self,mask):
        return [w for j,w in enumerate(self.worlds) if mask>>j&1]
    def win(self,a,required):
        while required and a>1:
            i,l,h=self.nodes[a]
            if required&((1<<i)-1):return False
            if required>>i&1:
                a=h
                required^=1<<i
            else:a=l
        return not required
    def score(self,a,weights):
        @cache
        def best(z):
            if z==1:return 0
            i,l,h=self.nodes[z]
            return max(best(l),weights[i]+best(h))
        return best(a)
    def split(self,a,part):
        f=1
        for m in part:
            f=self.product(f,self.projection(a,m))
        return f
