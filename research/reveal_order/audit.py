"""Recompute the highlighted joint masks with the independent row solver.
Check policy values with a word trie instead of integer bit counts.
"""
from sample import HERE,PREV,panel,packet,load
from scores import recover,scores,roots
from independent import wordlist,generate
from cover import optimize
from itertools import product,combinations
from collections import defaultdict
from pathlib import Path
import sys,json

def check_moves(v,words):
    moves={p:{w for j,w in enumerate(words) if h>>j&1} for p,h in v.items() if h}
    if not moves:return
    expected=scores(v)
    for name,pat in [('F','000'),('D','002'),('S','012'),('R','033'),('C','333')]:
        assert len(optimize(moves,pat,words))==expected[name]
    # Enumerate the second move chosen for each first reveal. If two first
    # reveals have different second moves, their histories remain distinct
    # even when the third decision forgets draw order.
    possible=defaultdict(lambda:defaultdict(list))
    for (a,b,c),ws in moves.items():possible[a][b].append(ws)
    values=roots(v)
    types=sorted(set(words[0]))
    for a,options in possible.items():
        # When no loss is possible between M and S their common value pins H.
        if values[a]['M']==values[a]['S']:continue
        contributions={}
        for i,j in combinations(range(4),2):
            x,y=types[i],types[j]
            xy={w for w in words if w.startswith(x+y)}
            yx={w for w in words if w.startswith(y+x)}
            for b,ws in options.items():
                for k,subset in [(i,xy),(j,yx),(-1,xy|yx)]:
                    contributions[i,j,b,k]=max(len(z&subset) for z in ws)
        m=h=0
        for policy in product(options,repeat=4):
            n=sum(contributions[i,j,policy[i],-1] if policy[i]==policy[j] else
                  contributions[i,j,policy[i],i]+contributions[i,j,policy[j],j]
                  for i,j in combinations(range(4),2))
            h=max(h,n)
            if len(set(policy))==1:m=max(m,n)
        assert m==values[a]['M'] and h==values[a]['H']

def run(binary,folder):
    obs=panel()
    direct,outer=[load(folder,model) for model in ('direct','outer')]
    low,high=recover(folder)
    for k,v in low.items():
        words=wordlist(packet(obs[k])[2])
        check_moves(v,words)
        if high[k]!=v:check_moves(high[k],words)
    cases=[]
    for k in [(8,80),(5,17),(20,52)]:
        o=obs[k]
        words,table=generate(binary,o)
        masks={path:m[2] for path,m in table.items() if m[2]}
        assert masks==outer[k]
        result=dict(game=k[0],locked=k[1],initial=o,words=words,
                    direct=scores(direct[k]),outer=scores(outer[k]),
                    direct_roots=roots(direct[k]),outer_roots=roots(outer[k]),
                    lower=scores(low[k]),upper=scores(high[k]),
                    prefixes={' '.join(p):dict(direct=direct[k].get(p,0),lower=low[k][p],
                      upper=high[k][p],outer=masks[p]) for p in sorted(masks)})
        cases.append(result)
    (folder/'cases.json').write_text(json.dumps(cases,indent=2)+'\n')
    print('Word recursion checked. Matrix masks agree on 008/80, 005/17 and 020/52.')

if __name__=='__main__':run(sys.argv[1],Path(sys.argv[2]))
