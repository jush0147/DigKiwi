"""Replay 160 end to end and cross-check every successful Wide decision tree."""
from reference import TYPES
from verify import Game,advance
from itertools import permutations
from pathlib import Path
import csv,gzip,json,sys
from collections import Counter

def holes(o):
    return [(1023^x).bit_length()-1 for x in reversed(o['rows'][:o['garbage_rows']])]

def historical(folder):
    with open(folder/'160.tsv')as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    assert len(rows)==160
    def obs(r):
        return dict(current=r['current'],next=list(r['next5']),hold=None if r['hold']=='-'else r['hold'],
                    locked=int(r['lock'])-1,remaining=100-int(r['cleared_before']),garbage_rows=int(r['visible_garbage']),
                    rows=list(map(int,r['rows_before_bottom_up'].split(','))))
    states=list(map(obs,rows))
    h=[]
    for o in states:
        d=100-o['remaining']
        assert d<=len(h)
        for j,x in enumerate(holes(o),d):
            if j==len(h):h.append(x)
            assert h[j]==x
    assert len(h)==100 and all(x!=y for x,y in zip(h,h[1:]))
    assert states[114:]==json.load(open(folder/'source.json'))['obs']
    assert not states[0]['hold']
    for j,(r,o)in enumerate(zip(rows,states,strict=True)):
        assert r['source']==('Flux-history'if j<114 else 'Wide-conditional')
        keys=r['keys'].split()
        if not j:
            assert keys[0]=='Hold'
            e=Game(o)
            e.start(o['current'])
            keys=keys[1:]
            nxt=states[1]
            o={**o,'current':o['next'][0],'hold':o['current'],'next':[nxt['current'],*nxt['next'][:4]]}
        q=o['current']+''.join(o['next'])+(states[j+1]['next'][-1]if j<159 else 'I')
        end=advance(o,keys,q,h[100-o['remaining']:])
        assert end['remaining']==100-int(r['cleared_after'])
        if j<159:assert end==states[j+1]
    assert end['remaining']==0 and end['locked']==160
    return dict(locks=len(states),keys=sum(len(r['keys'].split())for r in rows))

def wide(folder):
    cases=json.load(open(folder/'cases.json'))
    for v in json.load(gzip.open(folder/'wide.json.gz')):
        case=next(c for c in cases if c['name']==v['name']and c['t']==v['t'])
        p=case['problem']
        m=len(p['pool'])
        L=p['L']
        expected=case['scripts'][v['force']or case['id']]
        words=set()
        for entry in expected:
            w=p['bag'][entry['j']]
            words.add(w+next(x for x in p['pool']if x not in w))
        assert words==set(v['won'])and all(x==840 for x in v['won'].values())
        prefix=set([''])
        for w in words:
            for t in range(m+1):prefix.add(w[:t])
            for n in range(1,L-m):
                for x in permutations(TYPES,n):prefix.add(w+''.join(x))
        assert len(prefix)==len(v['data'])and prefix=={x for x,k in v['data']}
        root=case['o']
        h=holes(root)
        states={'':root}
        memo={}
        n=0
        for word,keys in v['data']:
            if not word:s=root
            else:
                prev=states[word[:-1]]
                s={**prev,'next':[*prev['next'][:-1],word[-1]]}
            assert s['remaining']>0
            tag=(tuple(s['rows']),s['remaining'],s['current'],s['hold'],tuple(keys))
            q=s['current']+''.join(s['next'])+'?'
            if tag not in memo:
                e=advance(s,keys,q,h[len(h)-s['remaining']:])
                memo[tag]=(e['hold'],e['remaining'],e['rows'])
            hold,rem,rows=memo[tag]
            assert (rem==0)==(len(word)==L-1)
            if not rem:n+=1
            else:states[word]=dict(rows=rows,locked=s['locked']+1,remaining=rem,garbage_rows=rem,
                                   hold=hold,current=q[1],next=list(q[2:7]))
        assert n==len(words)*840
        yield dict(name=v['name'],t=v['t'],forced=v['force'],prefixes=len(prefix),
                   transitions=len(memo),supportedOrders=len(words),completions=n)
if __name__=='__main__':
    p=Path(sys.argv[1])
    print(json.dumps(dict(trace=historical(p),wide=list(wide(p))),indent=2))
