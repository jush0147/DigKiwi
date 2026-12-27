"""Offline CPython only. One pass = solve the same loaded root trees with fresh caches."""
import csv,json,gc,time
from functools import lru_cache
from branch import pareto,tuples
from sparse import compress,merge,combined
from digits import dense,fill

def run(roots,sparse,memo):
    def product(a,b,B):
        if sparse:return merge(a,b,B)
        return pareto((i+j,u+v) for i,u in a for j,v in b)
    if memo:product=lru_cache(None)(product)

    @lru_cache(None)
    def visit(tree,B):
        cap,arms=tree
        opts=[(0,0),(B[0],cap)]
        if len(B)==1:
            opts.append((0,arms))
        elif not isinstance(arms,int):
            for arm in arms:
                val=visit(arm[0],B[1:])
                for child in arm[1:]:
                    val=product(val,visit(child,B[1:]),B)
                opts.extend(val)
        return compress(opts,B) if sparse else pareto(opts)
    combined.cache_clear()
    gc.collect()
    t=time.process_time_ns()
    result=[visit(tree,B) for tree,B in roots]
    elapsed=time.process_time_ns()-t
    count=visit.cache_info().currsize
    visit.cache_clear()
    pairs=-1
    if memo:
        pairs=product.cache_info().currsize
        product.cache_clear()
    return elapsed,count,pairs,result

if __name__=='__main__':
    roots=[(tuples(tr),tuple(B)) for key,B,tr in map(json.loads,open('target/trees'))]
    with open('target/bench.csv','w') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow(['round','memo','sparse','cpu_ns','subtrees','product_keys'])
        for r in range(6):
            for memo in (0,1):
                ans={}
                for m in [r%2,1-r%2]:
                    elapsed,count,pairs,ans[m]=run(roots,m,memo)
                    w.writerow([r,memo,m,elapsed,count,pairs])
                    out.flush()
                assert all(dense(u,b[0])==fill(v,b) for (_,b),u,v in zip(roots,ans[0],ans[1],strict=True))
