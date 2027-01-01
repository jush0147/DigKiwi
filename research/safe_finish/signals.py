"""One-bit counterfactual, with the bit restricted to functions of X."""
from collections import Counter
import json,sys
TYPES='IOTSZJL'
def classify(points,proof):
    go='5/1/1/-1'
    wait='5/1/2/1'
    upper=proof['upper']
    assert upper[wait]==[30,63] and upper[go]==[0,184]
    assert all(a==0 and b<=68 for k,(a,b) in upper.items() if k not in (go,wait))
    p,q=points['frontier']
    assert (p['early'],p['all'],q['early'],q['all'])==(30,63,0,184)
    assert {w['word'][0]for w in p['wins']if len(w['path'])==8}=={'J'}
    W=[{v['word']for v in r['wins']}for r in (p,q)]
    assert W[0]<=W[1]
    # Under each fixed first move the suffix decisions for distinct X are
    # independent. Combining the two policies on X-parts is therefore exact.
    fast={x:sum(w[0]==x for w in W[0]) for x in TYPES}
    steady={x:sum(w[0]==x for w in W[1]) for x in TYPES}
    assert fast['J']==steady['J']==30
    rest=TYPES.replace('J','')
    assert all(fast[x]<steady[x]for x in rest)
    signals=[]
    # Label the bit's J-side as one. Includes the constant partition.
    # A policy with 30 early wins must choose wait on this side.
    # Any second first action except go has total <=68 and cannot
    # combine with wait (<=63) to reach 184.
    for mask in range(64):
        side='J'+''.join(x for i,x in enumerate(rest)if mask>>i&1)
        n=sum((fast if x in side else steady)[x] for x in TYPES)
        signals.append([side,n])
    assert [s for s,n in signals if n>=184]==['J']
    return dict(X=TYPES,fast=fast,steady=steady,shared=len(W[0]),partitions=signals)
if __name__=='__main__':
    print(json.dumps(classify(*[json.load(open(p))for p in sys.argv[1:]]),indent=2))
