"""Remove strictly dominated supports once, at a single prefix depth."""
import json
import sys
from collections import Counter
from views import groups, trie, union, maximal
from slots import demand, count
from cuts import levels, menus, double

def reduced(paths,level,j,siblings):
    if siblings:
        kill={p for p,x in level.items() if any(
            p[:-1]==q[:-1] and x!=y and x&y==x for q,y in level.items())}
    else:
        keep=set(maximal(level.values()))
        kill={p for p,x in level.items() if x not in keep}
    return {p:m for p,m in paths.items() if p[:j] not in kill}

def check(table):
    stats=Counter()
    log=open('target/cuts-'+table,'w')
    with open('target/'+table) as f:
        for (key,g,d),row in zip(groups(table),map(json.loads,f),strict=True):
            assert list(key)==row[:4]
            best=row[8]
            for j,lv in enumerate(levels(d,g),1):
                # If one full route covers the union then it survives every cut.
                if row[6][-1]==1:
                    continue
                for siblings in (False,True):
                    mode=('siblings' if siblings else 'global',j)
                    small=reduced(d,lv,j,siblings)
                    if len(small)==len(d):
                        continue
                    assert union(small.values())==union(d.values())
                    stats[mode,'pruned']+=1
                    t=trie(small)
                    new=max(m.bit_count() for m in double(menus(t),False))
                    two=count(demand(t,2),2)
                    assert two<=new<=best
                    if two<best:
                        print(*key,*mode,best,new,two,file=log)
                        stats[mode,'two']+=1
                    if new<best:
                        stats[mode,'any']+=1
    log.close()
    print(table)
    for mode in sorted(set(k for k,w in stats)):
        print(*mode,*[stats[mode,h] for h in ('pruned','any','two')])

if __name__=='__main__':
    check(sys.argv[1])
