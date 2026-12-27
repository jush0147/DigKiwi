"""Stopping at the end of the latest already opened window. No future events as input."""
from collections import Counter
import json
from seam import chain

class Stream:
    def __init__(self,n,w):
        self.n=n
        self.w=w
        self.d=self.t=self.anchor=self.count=0
        self.target=w
        self.index=0
        self.latest=w
        self.rows=[]
        self.begin=self.depth=0
    def close(self):
        self.rows.append((self.index,self.begin,self.t,self.depth,self.d,self.latest-self.d))
        self.begin=self.t
        self.depth=self.d
    def consume(self,c):
        self.t+=1
        self.d+=int(c=='D')
        if c=='Z' and self.d>self.anchor and self.d+self.w<=self.n:
            self.anchor=self.d
            self.count+=1
            self.latest=self.d+self.w
            if self.target is None:
                self.close()
                self.target=self.latest
                self.index=self.count
        if self.target==self.d:
            self.close()
            self.target=self.latest if self.latest>self.d else None
            self.index=self.count if self.target else None
        if self.d==self.n and self.begin<self.t:self.close()

def run():
    blocks=Counter()
    lengths=Counter()
    count=Counter()
    with open('target/stages','w') as out:
        for src,i,s,L,_ in map(json.loads,open('target/games')):
            sim=Stream(100,9)
            for c in s:sim.consume(c)
            assert [r[0] for r in sim.rows if r[0]!=None]==chain([s[:t].count('D') for t in L],9)
            assert sum(r[2]-r[1] for r in sim.rows)==len(s)
            blocks[len(sim.rows)]+=1
            for a,l,r,x,y,z in sim.rows:
                if a==None:
                    count.update(gaps=1,gap_locks=r-l,gap_digs=y-x)
                else:
                    lengths[y-x]+=1
                    assert 1<=y-x<=9 and z<=8
                    count.update(active=1,locks=r-l,digs=y-x)
            print(json.dumps([src,i,sim.rows],separators=(',',':')),file=out)
    print('totals',dict(count))
    print('all stages per game',sorted(blocks.items()))
    print('digs per active stage',sorted(lengths.items()))
if __name__=='__main__':run()
