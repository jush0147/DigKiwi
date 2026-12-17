"""Scope historical SD-only exclusions without rewriting old datasets."""
import csv,gzip,json
from pathlib import Path
from collections import Counter
here=Path(__file__).resolve().parent
bank=here.parents[1]/'route_bank'
scale=here.parent/'scale'
def physical(r):
    return r['tests'][0][1]=='PROVED-UNSAT' and r['tests'][0][3]>0
rows={int(r['index']):r for r in csv.DictReader((bank/'index.csv').open())}
affected=[rows[r['index']] for r in json.loads((bank/'offline.json').read_text()) if physical(r)]
cases=[r for r in affected if r['certified']=='True']
tail=[dict(file=r['file'],turn=r['turn'],g=r['g']) for r in map(json.loads,gzip.open(scale/'physical.jsonl.gz')) if physical(r)]
summary=dict(scope='SD-only negative evidence; UNKNOWN for full motion',bank_bound=[int(r['index']) for r in affected],
    bank_shortest=[int(r['index']) for r in cases],bank_inclusion=[int(r['index']) for r in cases if int(r['saved'])==0],scale=tail)
print([len(v) for v in list(summary.values())[1:]],Counter((r['file'].split('-')[1],r['g']) for r in tail))
(here/'scope.json').write_text(json.dumps(summary,indent=2)+'\n')
