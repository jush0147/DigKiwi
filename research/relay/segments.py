"""Exploratory segment arithmetic on the archived 5,000 V2 pairs only."""
from collections import Counter
import csv
import gzip
from hashlib import sha256
import json
import subprocess

from neon import DEV,SOURCE,seeds


def segments():
    data=subprocess.check_output(['git','show',SOURCE+'results/games_15000.csv.gz'])
    assert sha256(data).hexdigest()=='7be75921311c4788adde551ece59c4b4519edca5c5f192520921ed0c1649940d'
    records={}
    for row in csv.DictReader(gzip.decompress(data).decode().splitlines()):
        if row['strategy'] in ('wide_v2','convert'):
            assert row['status']=='finish' and int(row['pieces'])>161
            x,y,z=[int(row[f'digs_at_{i}']) for i in (100,140,161)]
            records[row['seed'],row['strategy']]=(x,y-x,z-y)
    ids=seeds()
    assert len(records)==2*len(ids)
    policies={a:[records[s,a] for s in ids] for a in ('wide_v2','convert')}
    stats={}
    for a,values in policies.items():
        start=Counter(x for x,y,z in values)
        by140=Counter(x+y for x,y,z in values)
        last=Counter(z for x,y,z in values)
        close=Counter(y+z for x,y,z in values)
        stats[a]=dict(start=start,mid=Counter(y for x,y,z in values),
                      final21=last,final61=close,
                      # How many prefixes pass the required progress if the
                      # future is as good as the best such segment ever observed?
                      required100=100-max(close),required140=100-max(last),
                      meet100=sum(n for x,n in start.items() if x+max(close)>=100),
                      meet140=sum(n for x,n in by140.items() if x+max(last)>=100),
                      last21_for_best140=[z for x,y,z in values if x+y==max(by140)],
                      by140_for_best21=[x+y for x,y,z in values if z==max(last)],
                      triples_at_97=[list(v) for v in values if sum(v)>=97])
    # The hypothetical sums use independent choices for each segment
    # within a seed. Board, Hold and bag phase need not match at a splice.
    # This is neither a policy nor a bound on other routes.
    pairs=list(zip(*policies.values(),strict=True))
    stats['best_of_two']=Counter(max(sum(a),sum(b)) for a,b in pairs)
    stats['splice']=Counter(sum(map(max,zip(a,b))) for a,b in pairs)
    (DEV/'segments.json').write_text(json.dumps(stats,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    segments()
