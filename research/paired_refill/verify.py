"""Re-run four branches on a clean cache, omitting only timing and RSS."""
import os
import tempfile

with tempfile.TemporaryDirectory() as tmp:
    os.environ["PAIR_CACHE"]=tmp
    from trial import DATA,gzip,json,call

    def clean(row):
        return {k:v for k,v in row.items() if k not in
                ('rss','ticks','cpu_ns','peak_rss_kib','search_us') and not k.endswith('_ns')}

    def canonical(row):
        return json.loads(json.dumps(row),object_hook=clean)

    for i,j,a in ((0,0,0),(1,5,1),(2,3,0),(3,7,1)):
        with gzip.open(DATA/'batch0.jsonl.gz') as f:
            g=json.loads(list(f)[i])
        result=call((i,j,a))
        assert canonical(g['roll'])==canonical(call((i,-1,-1))[0])
        assert canonical(g['arms'][2*j+a])==canonical(result)
        print("verified",i,j,a,flush=True)
