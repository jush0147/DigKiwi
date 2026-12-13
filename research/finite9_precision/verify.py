"""Fresh replay of both policies and all four entry regimes."""
import os
import tempfile
import json
import gzip

with tempfile.TemporaryDirectory() as cache:
    os.environ['PAIR_CACHE']=cache
    from precision import call, DATA

    def clean(obj):
        return {k:v for k,v in obj.items() if k not in
                ('ticks','rss','search_us','peak_rss_kib') and not k.endswith('_ns')}

    def stable(r):
        return json.loads(json.dumps(r),object_hook=clean)

    with gzip.open(DATA/'batch0.jsonl.gz') as f:
        for line,j,a in zip(f,[0,8,16,19],[1,0,1,0],strict=True):
            g=json.loads(line)
            r=call((g['i'],j,a))
            assert stable(r)==stable(g['arms'][2*j+a])
            assert stable(call((g['i'],-1,-1))[0])==stable(g['roll'])
            print('replay',g['i'],j,a,flush=True)
