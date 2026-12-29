"""Post hoc rank reversals. Input order is AA AB BA BB, rows indexed by pieces."""
import gzip,json,sys,math
from pathlib import Path
raw=list(map(json.loads,gzip.decompress((Path(sys.argv[1])/'prefixes.gz').read_bytes()).splitlines()))
blocks=[raw[i:i+4] for i in range(0,len(raw),4)]
assert len(blocks)==32
def contrast(metric,d):
    y=[[v[metric][d-1]for v in group]for group in blocks]
    cross=[a-b-c+e for a,b,c,e in y]
    # Mean squared residual of the exact projection onto additive 2x2 matrices.
    sse=0
    for row in y:
        for j,z in enumerate(row):
            pred=(2*z+row[j^1]+row[j^2])/2-sum(row)/4
            sse+=(z-pred)**2
    assert sse==sum(c*c for c in cross)/4
    info=dict(rms=math.sqrt(sse/128),largest_block=max(range(32),key=lambda j:abs(cross[j])))
    info['example']=y[info['largest_block']]
    for name,j in [('holes',1),('pieces',2)]:
        diffs=[(row[j]-row[0],row[3]-row[3^j])for row in y]
        flips=[k for k,(a,b) in enumerate(diffs)if a*b<0]
        ties=[k for k,(a,b) in enumerate(diffs)if a*b==0]
        info[name]=dict(flip_count=len(flips),tie_count=len(ties),flips=flips,
                        irreducible_rank_cost=sum(min(abs(a),abs(b))for a,b in diffs if a*b<0)/64)
    return info
print(json.dumps({k:{d:contrast(k,d)for d in [10,25,50,75,100]}for k in ('both','actual')},indent=1))
