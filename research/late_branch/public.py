"""Lower bound after any successful rescue. Use only public information."""
from chase import first,inputs,endpoint,strip,sys,json

def cases(log):
    paths=first(log)
    for i in sorted(paths):
        rows,_,run=inputs(i)
        t,k=map(run['first'].get,['t','k'])
        o=rows[t]['observation']
        g=o['garbage_rows']
        if g<=k:continue
        cap=o['rows'][g:]
        while cap and not cap[-1]:cap.pop()
        holes=[(r^1023).bit_length()-1 for r in reversed(o['rows'][:g])]
        job=(str(i),o['hold'],cap,holes[:k],o['current']+''.join(o['next']))
        end=sorted(set(endpoint(job,p)for p in paths[i]))
        lower=min(j+1+strip(a,holes[k])for j,a,r in end)
        yield dict(i=i,o=o,k=k,end=end,lower=lower)

if __name__=='__main__':
    for v in cases(sys.argv[1]):print(json.dumps(v,separators=(',',':')))
