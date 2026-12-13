"""Replay archived requests and verify visible decisions without CPU/RSS noise."""
import gzip
import json

from trial import HERE, call, request


def strip(row):
    return {k:v for k,v in row.items() if k not in
            ('rss','ticks','peak_rss_kib','search_us') and not k.endswith('_ns')}


def canonical(row):
    return json.loads(json.dumps(row),object_hook=strip)


for lo,i,j,arm in [(0,0,0,'all'), (4,7,1,'first'), (16,18,1,'direct'), (16,17,0,'screen')]:
    with gzip.open(HERE/f'data/batch{lo}.jsonl.gz') as f:
        r = json.loads(list(f)[i-lo])
    actual = call(request(i,r['roll'],j,arm))
    assert canonical(actual)==canonical(r['pairs'][j][arm])
    print('verified',i,j,arm)
