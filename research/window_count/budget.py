"""Exact negative tests in a grounded-placement superset for the saved position."""
import json
import subprocess
from functools import lru_cache
from pathlib import Path
import sys
from time import process_time
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parent/"finite_cert"))
from probe import placements
s=json.loads((out/"state.json").read_text())
q=s["cur"]+"".join(s["q"])
board=list(s["rows"])
while board[-1]==0:board.pop()
@lru_cache(None)
def reachable(board,g,piece):
    state=dict(s, rows=board, g=g, cur=piece)
    data=subprocess.check_output([sys.argv[1],"children"],input=json.dumps(state).encode())
    return [(tuple(row),left) for row,left in json.loads(data)]

def solve(target,budget):
    start=process_time()
    import resource
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    @lru_cache(None)
    def dfs(b,g,pos,h,locks,physical):
        need=target-(s["g"]-g)
        if not need:return ()
        spare=budget-locks-need
        if spare<0 or sum(p!="O" for p in q[pos:]+(h or ""))<need:return None
        cur=q[pos] if pos<len(q) else None
        for swap,(piece,held) in enumerate(((cur,h),(h,cur))):
            if piece is None or (piece=="O" and not spare):continue
            if physical and not dfs(b,g,pos,h,locks,False):return None
            if physical:
                children=sorted(reachable(b,g,piece),key=lambda pair:pair[1])
            else:
                children=placements(b,g,piece,spare)
            for child,left in children:
                suffix=dfs(child,left,pos+1,held,locks+1,physical)
                if suffix is not None:return ((piece,swap,left,child),)+suffix
        return None
    # At most two preparation locks in each negative test. No ceiling clipping.
    assert (target,budget)==(4,7) or s["g"]+max(len(board)-s["g"],3)+4*(budget-target)<19
    sol=dfs(tuple(board),s["g"],0,s["hold"],0,(target,budget)==(4,7))
    info=dfs.cache_info()
    dfs.cache_clear()
    if (target,budget)==(4,7): assert sol is not None
    return dict(target=target,budget=budget,geometry_witness=sol,states=info.misses,cpu_s=process_time()-start+resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime-before.ru_utime-before.ru_stime)
print(json.dumps([solve(5,7),solve(4,6),solve(4,7)],indent=2))
