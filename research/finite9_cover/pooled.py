"""Exploratory breakdown only. New and original results are in extra.json."""
import json
from statistics import mean
from random import Random
from trial import HERE

data = json.loads((HERE/'data/extra.json').read_text())
all_deltas = [d for batch in data.values() for d in batch['all-screen']['differences']]
rng = Random(14327)
boot = sorted(mean(rng.choices(list(map(mean,all_deltas)), k=32)) for _ in range(10000))
print('exploratory pooled all-screen', mean(map(mean,all_deltas)),boot[249],boot[9749])
for arm in ['screen','all','direct']:
    lengths = [x for batch in data.values() for x in batch[arm]['lengths']]
    print(arm, 'mean',mean(lengths), 'low',sum(n<=13 for n in lengths),
          'CPU',mean(batch[arm]['mean']['cpu'] for batch in data.values()))
for k,stage in enumerate((0,10,40,60)):
    d = list(map(mean,all_deltas[k::4]))
    print('stage',stage,'pair means',d,'mean',mean(d))
