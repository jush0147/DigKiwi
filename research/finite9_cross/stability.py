"""Exploratory agreement checks on the two disjoint two-draw averages."""
import json
from analyze import DATA, describe, direction


def measure(rows):
    out = {}
    for k in ['I','under_S','under_C','native']:
        x = [p['first'][k] for p in rows]
        y = [p['second'][k] for p in rows]
        # Under independent conditional draws this estimates the second
        # moment of the entrance-level expected contrast, in locks squared.
        out[k] = dict(product=describe([a*b for a,b in zip(x,y)]),
                      agree=sum(a*b>0 for a,b in zip(x,y)),
                      reverse=sum(a*b<0 for a,b in zip(x,y)),
                      tied=sum(a*b==0 for a,b in zip(x,y)))
    for label in ['first','second','mean']:
        table=[[[] for _ in range(3)] for _ in range(3)]
        for p in rows:
            s,c=direction(p[label])
            table[s+1][c+1].append(p['i'])
        out[label]=table
    out['stable_strict']=[p['i'] for p in rows if 0 not in direction(p['first']) and
                          direction(p['first'])==direction(p['second'])]
    for a in ('CC','CS','SC'):
        # Exploratory tail contrast, evaluated per source like the lock count.
        diffs = [sum(int(c[a]<=13)-int(c['SS']<=13) for c in p['costs'])/len(p['costs'])
                 for p in rows]
        out[a+'_low_minus_SS'] = describe(diffs)
    return out


if __name__=='__main__':
    rows=json.loads((DATA/'results.json').read_text())['per_source']
    print(json.dumps(measure(rows),indent=2))
