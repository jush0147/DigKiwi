"""Aggregate again giving one vote to each window, choosing h before any reveals."""
import csv,json,sys
from collections import defaultdict

def summarize(rows):
    d=defaultdict(list)
    for r in rows:d[r['i'],r['t']].append(r)
    names='naive routed informed tight expanded second third full oracle'.split()
    fields=['game','t','feasible','bestHold']+names
    out=csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(fields)
    for (i,t),g in d.items():
        s=[max(v[name] for v in g)for name in names]
        h=''.join(v['h'] for v in g if v['full']==s[-2])
        out.writerow([i,t,''.join(v['h']for v in g),h]+s)

if __name__=='__main__':summarize(json.load(open(sys.argv[1]))['rows'])
