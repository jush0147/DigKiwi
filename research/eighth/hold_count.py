"""Count distinct source permutations supporting a prescribed sequence of locks.
No board, empty Hold or second bag. All types in 'bag' are distinct.
"""
from collections import Counter
from itertools import permutations
from math import factorial
import json

def orders(bag,hold,word):
    n,k=len(bag),len(word)
    assert len(set(bag))==n and len(hold)==1
    if k>n or Counter(word)-Counter(bag+hold):return 0
    if hold not in word:return factorial(n-k)
    j=word.index(hold)+1
    return 2**(k-j)*factorial(n-k+1)

def possible_words(pool,prefix=''):
    yield prefix
    for c in sorted(set(pool)):
        yield from possible_words(pool.replace(c,'',1),prefix+c)

def check(n,inside):
    bag='IOTSZJL'[:n]
    hold='I' if inside else 'X'
    observed=Counter()
    for tape in permutations(bag):
        # Both inputs, even if equivalent. Count each source permutation
        # only once per output word. No use of the formula here.
        states={('',hold)}
        observed['']+=1
        for cur in tape:
            states={(w+p,next_hold) for w,h in states
                    for p,next_hold in ((h,cur),(cur,h))}
            observed.update({w for w,h in states})
    exact={w:orders(bag,hold,w) for w in possible_words(bag+hold) if len(w)<=n}
    assert observed==exact and all(exact.values())
    return dict(n=n,inside=inside,permutations=factorial(n),words=len(exact),
                incidences=sum(observed.values()),by_length=[
                    sum(len(w)==j for w in observed) for j in range(n+1)])

if __name__=='__main__':
    results=[check(n,inside) for n in range(1,8) for inside in (True,False)]
    print(json.dumps(results,indent=2))
