from public7 import *
from dataclasses import dataclass
from functools import reduce
from operator import or_

@dataclass
class Act:
    wide:int
    token:str
    grade:int
    lo:int
    hi:int
    g:int
    cap:tuple
    @property
    def dig(self):return int(self.token.endswith(',-1'))
    @property
    def p(self):return PIECES[int(self.token[0])]

def parse(group):
    for line in group.splitlines():
        orig,move,status,l,h,g,*cap=line.split()
        a=Act(int(orig),move,int(status),int(l),int(h),int(g),tuple(map(int,cap)))
        assert a.lo&~a.hi==0 and (not a.lo or a.grade==2)
        yield a

def scan(folder):
    for i,tape in tapes(OLD):
        data=gzip.decompress((folder/f'{i:02}.gz').read_bytes()).decode()
        groups=data.split('@\n')
        assert groups.pop()==''
        for (o,d),raw in zip(visits(tape),groups,strict=True):
            acts=list(parse(raw))
            wide,=[a for a in acts if a.wide]
            mask=request(o,d)[5]
            t=o['locked']
            x=tape[t+1]['observation']['next'][-1]
            bit=1<<PIECES.index(x)
            assert bit&mask
            actual=o['remaining']-tape[t+7]['observation']['remaining']
            assert actual<5 or bit&wide.hi
            yield i,o,d,mask,acts,wide,actual

def union(acts):return reduce(or_,(a.hi for a in acts),0)
def both(acts):return len({a.dig for a in acts if a.grade==2})==2

def count(folder):
    c=Counter();ids=defaultdict(set);card=Counter()
    for i,o,d,m,acts,w,n in scan(folder):
        def add(k):
            c[k]+=1
            ids[k].add(i)
        add('all')
        card['acts']+=len(acts)
        card['open']+=sum(a.lo!=a.hi for a in acts)
        if any(a.lo!=a.hi for a in acts):add('gap')
        if w.dig:add('wide digs')
        if any(a.lo for a in acts):add('any')
        if any(a.lo==m for a in acts):add('perfect')
        if w.lo==m:add('wide perfect')
        if not w.hi and any(a.lo==m for a in acts):add('wide perfect lost')
        if not both(acts):continue
        add('choice')
        for b,name in enumerate(('prep','dig')):
            winners=[a for a in acts if a.dig==b and a.lo==m]
            other=[a for a in acts if a.dig!=b]
            if not winners:continue
            add(name+' perfect')
            if union(other)==0:
                add(name+' only')
                if w.dig!=b:
                    add(name+' only missed')
                    if any(a.p==w.p for a in winners):add(name+' only same')
                    if any(a.p==w.p and sum(x.bit_count() for x in a.cap)<=sum(x.bit_count() for x in w.cap)+1 for a in winners):add(name+' cheap')
                elif w.lo==m:
                    add(name+' only taken')
                    if n>=5:add(name+' only taken delivered')
            elif w.dig!=b and not w.hi:
                add(name+' weaker')
    print(card)
    for k,n in c.items():print(k,n,len(ids[k]))

if __name__=='__main__':count(Path(sys.argv[1]))
