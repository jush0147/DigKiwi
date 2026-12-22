"""Run after post.py. Check exact prefix deletion for every common call."""
import csv
from collections import Counter, defaultdict
from pathlib import Path
import subprocess

assert __debug__
src = Path('target/gate.rs').read_text()
for a,b in [
        ('struct GameCache {', 'struct GameCache {\n    visits: Vec<GlobalFailKey>,'),
        ('extra:FxHashSet::default(),', 'visits:Vec::new(), extra:FxHashSet::default(),'),
        ('self.nodes += 1;', 'self.nodes += 1; self.cache.visits.push(fk);')]:
    assert src.count(a) == 1
    src = src.replace(a,b)
Path('target/filter.rs').write_text(src)
subprocess.run(['cargo','build','--release','--locked','--bin','filter'],check=True)
paths = ['target/post/'+s for s in Path('seeds.txt').read_text().splitlines()]
with open('target/filter.csv','wb') as f:
    subprocess.run(['target/release/filter',*paths],check=True,stdout=f)

def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))

reference = {(r['seed'],r['target'],r['lock'],r['gate']):(r['outcome'],r['nodes'])
             for r in read('gate_calls.csv')}
totals = defaultdict(Counter)
seen = set()
for r in read('target/filter.csv'):
    k = (r['seed'],r['target'],r['lock'])
    m = r['mode']
    assert (k,m) not in seen
    seen.add((k,m))
    assert reference[k+(m,)] == (r['outcome'],r['nodes'])
    assert reference[k+('always',)] == (r['strong_outcome'],r['strong_nodes'])
    for group in [(r['target'],m), ('all','all')]:
        c = totals[group]
        c['queries'] += 1
        c['exhausted'] += int(r['outcome']=='Exhausted')
        c['became_proof'] += int(r['outcome']=='Exhausted' and r['strong_outcome']=='ProvedFalse')
        for key in ['nodes','strong_nodes','removed','retained','new_proofs']:
            c[key] += int(r[key])
assert len(seen) == 6*sum(k[3]=='always' for k in reference)
for group in sorted(totals):
    print(*group,dict(totals[group]))
