"""No collision library, cap or movement pruning. Expand even the unreachable placements."""
import sys,json
from functools import lru_cache
from collections import defaultdict
sys.path.insert(0,'../double_return')
from ceiling import trim,move,choose
def search(a,x,y):
    g=len(a['holes'])
    assert g==5 and a['q']=='S'
    holes=tuple(map(int,a['holes']))+(x,y)
    fixed=a['tape'][2:]+a['q']
    def nexts(b,H,d,k,p):
        for piece,hold in choose(p,H):
            for z in move(b,holes[d],piece,True):
                yield z,hold,d+1,k
            if k<2:
                for z in move(b,holes[d],piece,False):
                    yield z,hold,d,k+1
    @lru_cache(None)
    def dfs(b,H,d,k,letters,used):
        out=set()
        if d==5 and used<0:
            used=k
            if k<=1:out.add(('old',k))
        if d==7:return frozenset({(letters,used)})
        i=d+k
        draws=[fixed[i]] if i<6 else sorted(set('IJLOSTZ')-set(letters))
        for p in draws:
            tail=letters+p if i>=6 else letters
            for v in nexts(b,H,d,k,p):
                out.update(dfs(*v,tail,used))
        return frozenset(out)
    start=list(nexts(trim(a['actual']),a['carry'],0,0,fixed[0]))
    print('case',a['holes'],x,y,'geometric first outcomes',len(start),flush=True)
    rows={}
    for b in start:
        r=dfs(*b,'',-1)
        if r:rows[b]=sorted(r)
    print('states',dfs.cache_info().currsize,'nonempty',len(rows))
    for k,v in sorted(rows.items()):print(k,len(v),v[:8])
    dfs.cache_clear()
    return rows
