"""An exact finite-state compiler using relaxed tree optimization and conflict cuts."""
from collections import defaultdict,Counter
from graph import bits,index

def normalize(ids):
    by={}
    return {p:by.setdefault(k,len(by)) for p,k in ids.items()}

def projections(ids,nxt,sem,support):
    norise={p:(t,d,h,b) for p,(t,d,G,h,b) in ids.items()}
    compact={}
    trans={}
    for p in sorted(ids,key=len,reverse=True):
        # Require a physical actuator to realize a chosen successor type.
        k=('go',tuple(sorted({compact[q] for q in nxt[p].values()}))) if p in nxt else ('end',support[p])
        compact[p]=trans.setdefault(k,len(trans))
    canon={}
    for p,key in norise.items():
        assert canon.setdefault(key,sem[p])==sem[p]
    result=[normalize(x) for x in (ids,norise,sem,compact)]
    for a,b in zip(result,result[1:]):
        check={}
        for p,x in a.items():
            assert check.setdefault(x,b[p])==b[p]
    return result

def trim(table):
    # State: success set -> (needed entries, selected leaves).
    if len(table)<2:
        return table
    out={}
    for m in sorted(table,key=lambda x:(table[x][0],-x.bit_count(),x)):
        if not any(m & n==m for n in out):
            out[m]=table[m]
    return out

class Problem:
    def __init__(self,d,start,g):
        self.d=d
        self.start,self.g=start,g
        self.ids,self.nxt,sem,self.support=index(d,start,g)
        self.codes=projections(self.ids,self.nxt,sem,self.support)
        self.total=self.support[()].bit_count()
        self.leaves=list(d)
        self.number={p:i for i,p in enumerate(self.leaves)}
        self.parents=[[p[:j] for j in range(1,len(p)+1)] for p in self.leaves]
        self.calls=0
        self.memos={}

    def optimize(self,M,limits):
        """Relax all aggregate quotas, retaining per-history quotas."""
        self.calls+=1
        def dp(p):
            quota=limits.get(p,M if p else 1)
            if not quota:
                return {}
            if p in self.d:
                return {self.d[p]:(1,1<<self.number[p])}
            tab={0:(0,0)}
            for q in self.nxt[p].values():
                opts=dp(q)
                if not opts: continue
                more=tab.copy()
                for x,(a,left) in tab.items():
                    for y,(b,right) in opts.items():
                        c=a+b
                        if c>2*quota: continue
                        z=x|y
                        val=(c,left|right)
                        old=more.get(z)
                        if old is None or c<old[0] or (c==old[0] and val[1].bit_count()<old[1].bit_count()):
                            more[z]=val
                tab=trim(more)
            del tab[0]
            return trim({x:((c+1)//2,m) for x,(c,m) in tab.items()})
        return dp(())

    def needed(self,mask):
        # Trace the signals backwards through the selected prefix tree.
        children=Counter()
        used=set()
        for i in bits(mask):
            used.update(self.parents[i])
        n={}
        for p in sorted(used,key=lambda a:(-len(a),a)):
            n[p]=1 if p in self.d else (children[p]+1)//2
            children[p[:-1]]+=n[p]
        assert children[()]<=2
        return n

    def conflict(self,mask,code,M):
        if mask not in self.memos:
            self.memos[mask]=self.needed(mask)
        bins=defaultdict(dict)
        for p,n in self.memos[mask].items():
            group=bins[code[p]]
            group[p]=n
            if sum(group.values())>M:
                return group
        return None
