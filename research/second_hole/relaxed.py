"""Independent set enumeration for the smallest post-refill conflict.
Even allow arbitrary grounded placements, no ordinary height bound and both future pieces known
once b is committed. For each b, a conditional upper bound on what could be reached.
"""
import sys,json
from itertools import permutations
from functools import lru_cache
sys.path.insert(0,'../double_return')
from ceiling import choose,move,trim

a=list(map(json.loads,open("target/roots")))[92]
assert a["holes"]=="1230" and a['tape']=='JOZTSIL' and a['q']=='JOTZ'
assert a["carry"]=='O' and trim(a['actual'])==(1020,576)
x,y,q=5,8,'O'
holes=tuple(map(int,a["holes"]))+(x,y)
fixed=a["tape"][2:]+q
def steps(b,hld,d,n,cur):
    for p,u in choose(cur,hld):
        for z in move(b,holes[d],p,True):
            yield z,u,d+1,n
        if n<2:
            for z in move(b,holes[d],p,False):
                yield z,u,d,n+1

@lru_cache(None)
def depths(b,hld,d,n,rs):
    if d==6:return 2
    best=int(d==5)
    tape=fixed+rs
    for nxt in steps(b,hld,d,n,tape[d+n]):
        best=max(best,depths(*nxt,rs))
        if best==2:break
    return best

letters=[''.join(t) for t in permutations('JTZ',2)]
print('r+s',letters)
classes={}
for root in steps(trim(a['actual']),a['carry'],0,0,fixed[0]):
    values=tuple(depths(*root,rs) for rs in letters)
    classes[root]=values
    if max(values):
        print('b',root,'depths',values,'upper X Y',sum(v>0 for v in values),sum(v==2 for v in values))
print('total b',len(classes),'nonempty',sum(bool(max(v)) for v in classes.values()))
assert all(sum(t>0 for t in v)<=4 or max(v)==1 for v in classes.values())
assert all(sum(t==2 for t in v)<=4 for v in classes.values())
