"""Same-entry replication. Keep the selected extremes apart from all-entry estimates."""
from collections import Counter
import gzip
import json
from random import Random
from statistics import mean

from analyze import metrics
from conditional import WIN, LOSE, TARGET, verify, load_pilot
from replicate import ARMS, HERE, validate, old


def delta(p):
    return len(p['all']['finite'])-len(p['screen']['finite'])


def summary(rows):
    per_entry = [mean(map(delta, group)) for group in rows]
    rng = Random(14427)
    m = len(rows)
    boot = sorted(sum(rng.choices(per_entry, k=m))/m for _ in range(10000))
    pairs = sum(rows, [])
    d = list(map(delta, pairs))
    out = dict(n=len(pairs),mean=mean(per_entry),ci=[boot[249],boot[9749]],
               wins=sum(x<0 for x in d), ties=d.count(0), losses=sum(x>0 for x in d))
    for a in ARMS:
        games = [p[a] for p in pairs]
        ms = [metrics(g) for g in games]
        avg = {k:mean(row[k] for row in ms) for k in ms[0]}
        out[a] = dict(mean=avg, distribution=Counter(row['locks'] for row in ms),
                      low=sum(row['low'] for row in ms), peak_kib=max(g['rss'] for g in games))
    return out


def continuation(game, target):
    dug=0
    for k,t in enumerate(game['continuation'],1):
        dug += t['dug']
        if dug==target:
            return len(game['finite'])+k
    raise AssertionError


def report():
    sources = [r for lo in range(0,32,4) for r in old(lo)]
    assert [r['i'] for r in sources if max(map(delta,r['pairs']))<0] == WIN
    assert [r['i'] for r in sources if min(map(delta,r['pairs']))>0] == LOSE
    ds = load_pilot()
    for i, pairs in ds.items():
        validate(sources[i],pairs)
    for i in range(4,32):
        path=HERE/f'data/check{i}.json.gz'
        if not path.exists():
            continue
        with gzip.open(path) as f:
            pairs = json.load(f)
        assert len(pairs)==(4 if i in TARGET else 2)
        verify(sources[i],pairs)
        ds[i]=pairs
    pilot=sum([ds[i] for i in range(4)],[])
    out=dict(pilot=summary([ds[i] for i in range(4)]))
    out['pilot']['post']={k:{a:[continuation(p[a], k) for p in pilot] for a in ARMS} for k in (3,10)}
    out['sources']={i: dict(discovery=list(map(delta,sources[i]['pairs'])),
                           independent=list(map(delta,ds[i]))) for i in sorted(ds)}
    out['available']=len(ds)
    for name, ids in [('won',WIN), ('lost',LOSE)]:
        if all(i in ds for i in ids):
            out[name]=summary([ds[i] for i in ids])
    if len(ds)==32:
        for key,ids in [('all',range(32)),('first',range(16)),('second',range(16,32))]:
            out[key]=summary([ds[i][:2] for i in ids])
        old_avgs = [mean(map(delta,r['pairs'])) for r in sources]
        new_avgs = [mean(map(delta,ds[i][:2])) for i in range(32)]
        # Post hoc estimate of the two-suffix selector. Discovery only, no
        # simulator seed or continuation labels are available to the player.
        for key, ids in [('any_advantage',[i for i,d in enumerate(old_avgs) if d<0]),
                         ('both_advantage',WIN)]:
            out[key]=dict(selected=ids, discovery=sum(old_avgs[i] for i in ids)/32,
                          independent=sum(new_avgs[i] for i in ids)/32)
    return out


if __name__ == '__main__':
    print(json.dumps(report(),indent=2))
