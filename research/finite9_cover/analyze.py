"""Recompute paired source results and inspect the search traces."""
import gzip
import json
from collections import Counter
from random import Random
from statistics import mean

from trial import ARMS, HERE, validate


def read():
    records = []
    for lo in range(0, 16, 4):
        with gzip.open(HERE/f'data/batch{lo}.jsonl.gz') as f:
            for line in f:
                r = json.loads(line)
                assert r['i'] == len(records)
                validate(r)
                records.append(r)
    assert len(records) == 16
    return records


def metrics(game):
    turns = game['finite']
    cpu = sum(t['performance']['cpu_ns'] for t in turns)/1e9
    phases = [p for t in turns for s in t['performance']['searches'] for p in s['phases']]
    # The finite solver never calls either BC-4 scoring path.
    for t, trace in zip(turns, game.get('cover', [])):
        pp = t['performance']['searches'][0]['phases']
        assert not any(p['linear_evals'] or p['mlp_evals'] or p['feature_extractions'] for p in pp)
        assert sum(p['placement_simulations'] for p in pp) == trace['expanded'] == t['nodes']
    k = next(j for j,t in enumerate(turns) if t['before']['garbage']==4)
    return dict(locks=len(turns), low=int(len(turns)<=13), skims=sum(t['lines']-t['dug'] for t in turns),
                exit_cells=turns[-1]['ordinary_cells_after'], to4=k, from4=len(turns)-k,
                cpu=cpu, nodes=sum(t['nodes'] for t in turns),
                placements=sum(p['placement_simulations'] for p in phases),
                mlp=sum(p['mlp_evals'] for p in phases))


def compare(rows, a, b):
    diffs = [[len(p[a]['finite'])-len(p[b]['finite']) for p in r['pairs']] for r in rows]
    delta = [mean(x) for x in diffs]
    rng = Random(14327)
    boot = sorted(mean(rng.choices(delta,k=len(rows))) for _ in range(10000))
    flat = sum(diffs, [])
    return dict(mean=mean(delta), ci=[boot[249],boot[9749]], wins=sum(x<0 for x in flat),
                ties=flat.count(0), losses=sum(x>0 for x in flat),
                both_win=[i for i,x in enumerate(diffs) if max(x)<0],
                both_lose=[i for i,x in enumerate(diffs) if min(x)>0], differences=diffs)


def diagnostic(pairs):
    games = [p['all'] for p in pairs]
    calls = [t for g in games for t in g['cover']]
    samples = [c for t in calls for _, _, costs in t['candidates'] for c in costs]
    roots = [g['cover'][0] for g in games]
    predictions = []
    for t in roots:
        best = min(t['candidates'],key=lambda x: (sum(x[2]), x[1]))
        assert best[0] == t['chosen']
        predictions.append(mean(best[2]))
    known = []
    for g in games:
        for k, t in enumerate(g['cover']):
            if t['known_finish'] is not None:
                known.append(len(g['finite'])-k-t['known_finish'])
                break
    assert len(known)==len(games)
    hits = [t for t in calls if t['candidates']]
    return dict(decisions=len(calls), sampled=len(hits), sampled_worlds=len(samples),
                unfinished=samples.count(27), mean_open_prediction=mean(predictions),
                open_predictions=predictions[::2], gap=mean(len(g['finite'])-v for g,v in zip(games,predictions)),
                overridden=sum(t['candidates'][0][0]!=t['chosen'] for t in hits),
                overridden_openings=sum(t['candidates'][0][0]!=t['chosen'] for t in roots[::2]),
                same_opener_sources=[i for i,p in enumerate(pairs[::2])
                                     if p['screen']['finite'][0]['inputs']==p['all']['finite'][0]['inputs']],
                actual_minus_first_visible_finish=Counter(known))


def analyze():
    rows = read()
    pairs = [p for r in rows for p in r['pairs']]
    result = dict(rows=len(rows), comparisons={}, arms={}, trace=diagnostic(pairs))
    for a,b in [('all','screen'),('first','screen'),('all','first')]:
        result['comparisons'][f'{a}-{b}'] = compare(rows,a,b)
    for arm in ARMS:
        games = [p[arm] for p in pairs]
        obs = [metrics(g) for g in games]
        avg = {k:mean(o[k] for o in obs) for k in obs[0]}
        result['arms'][arm] = dict(mean=avg, count=len(games), distribution=Counter(o['locks'] for o in obs),
            low=sum(o['low'] for o in obs), ms_lock=1000*avg['cpu']/avg['locks'],
            peak_kib=max(g['rss'] for g in games), lengths=[o['locks'] for o in obs])
    return result


if __name__ == '__main__':
    print(json.dumps(analyze(),indent=2))
