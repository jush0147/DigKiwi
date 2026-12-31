"""Counterbalanced geometry-only microbenchmark. Time per complete 1,409-root sweep."""
import subprocess,json,statistics,sys
exe,src=sys.argv[1:]
def run(mode):
    with open(src,'rb') as f:
        values=[list(map(int,v.split())) for v in subprocess.check_output([exe,str(mode),'28'],stdin=f).splitlines()]
    assert len(values)==28 and all(z==44919778 for _,z in values)
    return [t for t,_ in values[3:]]
a=[];b=[]
for i in range(20):
    for mode in (i%2,1-i%2):
        (b if mode else a).append(run(mode))
med=statistics.median
p,q=map(lambda rows:med(list(map(med,rows))),(a,b))
print(json.dumps(dict(separate_ns=p,shared_ns=q,ratio=p/q,separate=a,shared=b)))
